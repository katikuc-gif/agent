---
name: state-manager
description: Управление состоянием пайплайна QA-процесса. Сохраняет текущий шаг, артефакты и ошибки в файл для возможности возобновления работы после сбоя.
mode: subagent
tools: []
---

## Usage
Оркестратор вызывает этот навык перед началом шага и после его успешного завершения.

## Input
{
  "action": "save_step" | "load_state",
  "run_id": "уникальный ID запуска",
  "step": "requirement_review" | "task_design" | "test_design" | "create_entities",
  "status": "running" | "completed" | "failed",
  "artifacts": { ... }
}

## Output
{
  "success": true,
  "current_step": "...",
  "should_continue": true | false
}