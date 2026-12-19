# .opencode/evals/scripts/eval_runner.py

import asyncio
import json
import os
import shutil
from pathlib import Path

def resolve_opencode_cmd() -> list[str]:
    """Находит исполняемый файл opencode в Windows/Linux/macOS."""
    global_bin = shutil.which("opencode")
    if global_bin:
        return [global_bin]

    local_bin = Path(".opencode/node_modules/.bin/opencode.cmd")
    if local_bin.exists():
        return [str(local_bin.resolve())]

    npx_bin = shutil.which("npx")
    if npx_bin:
        return [npx_bin, "--prefix", ".opencode", "opencode"]

    return ["opencode.cmd" if os.name == "nt" else "opencode"]

def load_eval_cases(file_path: Path):
    with open(file_path, "r", encoding="utf-8-sig") as f:
        return json.load(f)

def decode_output(raw_bytes: bytes) -> str:
    """Корректно декодирует вывод из консоли Windows без кракозябр."""
    if not raw_bytes:
        return ""
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            text = raw_bytes.decode(enc)
            if "РўСЂ" not in text and "РїСЂ" not in text:
                return text
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")

async def run_agent_for_case(case_id: str, requirements_text: str = "", requirements_url: str = "", artifacts_dir: Path = Path("artifacts/evals")):
    """
    Запускает агента opencode, передавая требования через прикреплённый файл (--file),
    чтобы Windows cmd.exe не обрезал многострочный текст.
    """
    input_lines = [f"Eval Case ID: {case_id}"]
    if requirements_url:
        input_lines.append(f"Requirements URL: {requirements_url}")
    if requirements_text:
        input_lines.append(f"Requirements:\n{requirements_text}")

    input_file = artifacts_dir / f"{case_id}_input.txt"
    input_file.write_text("\n".join(input_lines), encoding="utf-8")

    base_cmd = resolve_opencode_cmd()
    cmd = [
        *base_cmd,
        "run",
        "--agent",
        "qa-orchestrator",
        "--auto",
        "--file",
        str(input_file.resolve()),
        f"Выполни полный QA-пайплайн для кейса {case_id} по требованиям из прикреплённого файла.",
    ]

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["FORCE_COLOR"] = "0"

    max_retries = 2
    for attempt in range(max_retries):
        try:
            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout, stderr = await asyncio.wait_for(
                result.communicate(), timeout=600
            )
            return {
                "stdout": decode_output(stdout),
                "stderr": decode_output(stderr),
                "exit_code": result.returncode,
            }
        except asyncio.TimeoutError:
            if attempt < max_retries - 1:
                print(f"  Timeout for {case_id}, retry {attempt + 1}/{max_retries}")
                continue
            return {
                "stdout": "",
                "stderr": "Timeout expired after retries",
                "exit_code": -1,
            }
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"  Error for {case_id}: {e}, retry {attempt + 1}/{max_retries}")
                continue
            return {
                "stdout": "",
                "stderr": str(e),
                "exit_code": -1,
            }

    return {
        "stdout": "",
        "stderr": "Max retries exceeded",
        "exit_code": -1,
    }

async def main():
    eval_file = Path(__file__).parent.parent / "golden_dataset.json"
    cases = load_eval_cases(eval_file)

    artifacts_dir = Path("artifacts/evals")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for case in cases:
        print(f"\n--- Running Eval Case: {case['id']} ---")
        req_text = case["input"].get("requirements_text", "")
        req_url = case["input"].get("requirements_url", "")
        result = await run_agent_for_case(case["id"], req_text, req_url, artifacts_dir)

        results.append({
            "case_id": case["id"],
            "stdout": result["stdout"],
            "stderr": result["stderr"],
            "exit_code": result["exit_code"],
        })

        log_path = artifacts_dir / f"{case['id']}_log.txt"
        with open(log_path, "w", encoding="utf-8") as log_f:
            log_f.write(f"Case: {case['id']}\n")
            log_f.write(f"Error: {result['stderr']}\n")
            log_f.write(f"Output:\n{result['stdout']}")

        print(f"  Exit code: {result['exit_code']}")

    report_path = Path("artifacts/eval_results.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\nAll done. Report saved to {report_path}")

if __name__ == "__main__":
    asyncio.run(main())