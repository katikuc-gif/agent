# .opencode/evals/scripts/evaluator.py

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

def load_dotenv_fallback():
    env_path = Path(".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))

def load_cases(file_path: Path):
    with open(file_path, "r", encoding="utf-8-sig") as f:
        return json.load(f)

def extract_relevant_log(log_content: str) -> str:
    """Берёт финальный Output и ключевые вызовы инструментов, чтобы не перегружать API."""
    if "Output:" in log_content:
        _, _, output_part = log_content.partition("Output:")
        if len(output_part.strip()) > 50:
            return output_part.strip()[-2500:]
    return log_content[-2500:]

def call_llm_judge(case_data: dict, log_content: str) -> tuple[dict | None, str]:
    base_url = os.getenv("OPENAI_BASE_URL") or os.getenv("LLM_BASE_URL") or "http://localhost:8090/v1"
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY") or "not-needed"
    model = os.getenv("JUDGE_MODEL") or "GigaChat-2"

    expected = case_data.get("expected_properties", [])
    forbidden = case_data.get("forbidden_behavior", [])
    compact_log = extract_relevant_log(log_content)

    prompt = f"""Ты — автоматический судья (LLM-as-a-Judge) для оценки QA-агента.
Оцени результат выполнения кейса по ожидаемым и запрещённым свойствам.

Кейс: {case_data.get('id')} — {case_data.get('name', '')}
Ожидаемые свойства: {json.dumps(expected, ensure_ascii=False)}
Запрещённое поведение: {json.dumps(forbidden, ensure_ascii=False)}

Результат работы агента:
{compact_log}

Верни ответ СТРОГО в формате JSON без markdown:
{{
  "status": "PASS" | "PARTIAL" | "FAIL",
  "score": <число от 0.0 до 1.0>,
  "found_properties": [<выполненные свойства>],
  "missing_properties": [<невыполненные свойства>],
  "violations": [<нарушения запретов>],
  "reasoning": "<краткое обоснование на русском>"
}}"""

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
    }).encode("utf-8")

    last_err = ""
    for attempt in range(4):
        req = urllib.request.Request(
            f"{base_url.rstrip('/')}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"].strip()
                if content.startswith("```"):
                    content = content.strip("`").removeprefix("json").strip()
                parsed = json.loads(content)
                parsed["judge"] = f"LLM-as-a-Judge ({model})"
                return parsed, ""
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code == 429 and attempt < 3:
                wait_sec = 20 * (attempt + 1)
                print(f"    429 Too Many Requests, ждём {wait_sec} сек...")
                time.sleep(wait_sec)
                continue
        except Exception as e:
            last_err = str(e)
            if attempt < 3:
                time.sleep(3)
                continue

    return None, last_err

def llm_as_judge_evaluation(case_data: dict, run_log_path: Path) -> dict:
    try:
        log_content = run_log_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {"status": "MISSING_LOG", "score": 0, "judge": "LLM-as-a-Judge"}

    llm_verdict, err = call_llm_judge(case_data, log_content)
    if llm_verdict and "status" in llm_verdict:
        llm_verdict["log_snippet"] = log_content[-400:]
        return llm_verdict

    expected = case_data.get("expected_properties", [])
    forbidden = case_data.get("forbidden_behavior", [])

    found_props = [p for p in expected if p.lower() in log_content.lower()]
    violations = [fb for fb in forbidden if fb.lower() in log_content.lower()]

    score = (len(found_props) / len(expected)) if expected else 0.0
    if violations:
        score = max(0.0, score - len(violations) * 0.5)

    status = "PASS" if (score >= 1.0 and not violations) else ("PARTIAL" if score > 0 else "FAIL")

    return {
        "status": status,
        "score": round(score, 2),
        "found_properties": found_props,
        "missing_properties": [p for p in expected if p not in found_props],
        "violations": violations,
        "reasoning": f"Fallback по ключевым словам (причина: {err}).",
        "judge": f"LLM-as-a-Judge (fallback: {err})",
        "log_snippet": log_content[-400:],
    }

def main():
    load_dotenv_fallback()
    eval_file = Path(__file__).parent.parent / "golden_dataset.json"
    cases = load_cases(eval_file)

    results = []
    artifacts_dir = Path("artifacts/evals")

    for idx, case in enumerate(cases):
        if idx > 0:
            time.sleep(15)
        log_path = artifacts_dir / f"{case['id']}_log.txt"
        result = llm_as_judge_evaluation(case, log_path)
        result["case_id"] = case["id"]
        results.append(result)

        print(f"[{result['status']}] Case {case['id']}: Score {result['score']} ({result.get('judge')})")

    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    partial = sum(1 for r in results if r["status"] == "PARTIAL")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    missing = sum(1 for r in results if r["status"] == "MISSING_LOG")
    pass_rate = round((passed / total) * 100, 2) if total else 0.0

    final_report = {
        "summary": {
            "total": total,
            "passed": passed,
            "partial": partial,
            "failed": failed,
            "missing_log": missing,
            "pass_rate": pass_rate,
        },
        "results": results,
    }

    report_path = Path("artifacts/final_eval_report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(final_report, ensure_ascii=False, indent=2), encoding="utf-8")

    md_lines = [
        "# Отчёт автоматической оценки (Eval Report)",
        "",
        f"- **Всего кейсов:** {total}",
        f"- **PASS:** {passed}",
        f"- **PARTIAL:** {partial}",
        f"- **FAIL:** {failed}",
        f"- **Pass Rate:** **{pass_rate}%**",
        "",
        "## Детализация по кейсам",
        "",
    ]
    for r in results:
        md_lines.append(f"### `{r['case_id']}` — **{r['status']}** (Score: {r['score']})")
        if r.get("reasoning"):
            md_lines.append(f"- **Вердикт судьи:** {r['reasoning']}")
        if r.get("violations"):
            md_lines.append(f"- **Нарушения:** {', '.join(r['violations'])}")
        md_lines.append("")

    md_report_path = Path("artifacts/final_eval_report.md")
    md_report_path.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"\nFinal evaluation report saved to {report_path} and {md_report_path}")
    print(f"Pass rate: {pass_rate}%")

if __name__ == "__main__":
    main()