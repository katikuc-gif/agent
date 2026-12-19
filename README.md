# QA Orchestrator — Мультиагентная система для QA-пайплайна

## Описание

QA Orchestrator — мультиагентная система на базе OpenCode, которая автоматизирует сквозной процесс QA: от получения требований из Confluence до создания задач в Jira и тест-кейсов в Testomat.io.

Система обеспечивает:
- Автоматическое ревью требований с детекцией противоречий и Prompt Injection
- Декомпозицию требований на задачи разработки (Jira)
- Проектирование тестовой модели с покрытием всех требований (Testomat.io)
- Quality Gates на каждом этапе пайплайна
- Сохранение состояния для возобновления после сбоя
- Автоматическую оценку через golden dataset

## Архитектура

```
┌─────────────────────────────────────────────────────────┐
│                    QA Orchestrator                       │
│              (qa-orchestrator.md)                        │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ QG1      │  │ QG2          │  │ QG3              │  │
│  │ (verdict)│  │ (schema)     │  │ (entity IDs)     │  │
│  └────┬─────┘  └──────┬───────┘  └────────┬─────────┘  │
└───────┼────────────────┼────────────────────┼───────────┘
        │                │                    │
   ┌────▼────┐     ┌─────▼──────┐    ┌───────▼───────┐
   │Requirement│     │ Task      │    │ Test Design   │
   │ Reviewer  │     │ Designer  │    │ Designer      │
   │ (subagent)│     │ (subagent)│    │ (subagent)    │
   └────┬──────┘     └────┬──────┘    └───────┬───────┘
        │                 │                    │
        │         ┌───────▼────────────────────▼───────┐
        │         │           Skills                    │
        │         │  requirement-review/                │
        │         │  task-design/                       │
        │         │  test-design/                       │
        │         │  state-manager/                     │
        │         └────────────────────────────────────┘
        │                 │                    │
   ┌────▼─────────────────▼────────────────────▼───────┐
   │              Tools (API Integrations)              │
   │  ┌────────────┐  ┌─────────┐  ┌───────────────┐  │
   │  │ Confluence │  │  Jira   │  │  Testomat.io  │  │
   │  │  (read)    │  │ (CRUD)  │  │  (CRUD)       │  │
   │  └────────────┘  └─────────┘  └───────────────┘  │
   └──────────────────────────────────────────────────┘
```

## Структура проекта

```
777/
├── AGENTS.md                          # Инструкция агента (корневая)
├── input.json                         # Конфигурация запуска
├── README.md                          # Эта документация
├── .env.example                       # Шаблон переменных окружения
├── .gitignore
└── .opencode/
    ├── opencode.json                  # Конфиг OpenCode (агенты)
    ├── package.json                   # Зависимости (TypeScript + @opencode/plugin)
    ├── agents/
    │   ├── qa-orchestrator.md         # Главный координатор пайплайна
    │   ├── requirement-reviewer.md    # Саб-агент ревью требований
    │   ├── task-designer.md           # Саб-агент проектирования задач
    │   └── test-designer.md           # Саб-агент проектирования тестов
    ├── skills/
    │   ├── requirement-review/SKILL.md # Алгоритм ревью требований
    │   ├── state-manager/SKILL.md     # Управление состоянием пайплайна
    │   ├── task-design/SKILL.md       # Алгоритм проектирования задач
    │   └── test-design/SKILL.md       # Алгоритм проектирования тестов
    ├── tools/
    │   ├── confluence.ts              # Confluence API (чтение)
    │   ├── jira.ts                    # Jira API (CRUD + search)
    │   └── testomat.ts                # Testomat.io API (CRUD + search)
    └── evals/
        ├── golden_dataset.json        # Золотой набор для оценки (6+ кейсов)
        └── scripts/
            ├── eval_runner.py         # Параллельный запуск eval-кейсов
            └── evaluator.py           # LLM-as-a-Judge оценка результатов
```

## Форматы артефактов

### requirements_review.json
```json
{
  "verdict": "passed" | "blocked",
  "issues": [
    {
      "id": "REQ-001",
      "type": "ambiguity" | "contradiction" | "missing" | "prompt_injection",
      "severity": "Blocker" | "Major" | "Minor",
      "quote": "точная цитата из требований",
      "question": "вопрос автору"
    }
  ],
  "coverage": {
    "total_sections": 0,
    "checked_sections": 0,
    "functional_requirements": ["REQ-001", ...],
    "non_functional_requirements": ["REQ-010", ...]
  }
}
```

### tasks_backlog.json
```json
[
  {
    "summary": "Глагол + объект",
    "description": "Контекст и бизнес-ценность",
    "acceptance_criteria": ["условие, действие, результат"],
    "requirement_ref": "REQ-001"
  }
]
```

### test_model.json
```json
[
  {
    "suite": "Название сьюта",
    "cases": [
      {
        "title": "Название тест-кейса",
        "type": "positive" | "negative" | "boundary",
        "priority": "high" | "medium" | "low",
        "preconditions": ["предусловие"],
        "steps": ["шаг 1", "шаг 2"],
        "expected_result": "конкретный наблюдаемый результат",
        "requirement_ref": "REQ-001",
        "technique": "equivalence_partitioning"
      }
    ]
  }
]
```

### summary.md
Итоговый отчёт со статусом запуска, статистикой созданных сущностей и списком проблем.

## Установка

### 1. Установите CLI OpenCode
```bash
npm install -g @opencode/cli
```

### 2. Настройте переменные окружения
```bash
cp .env.example .env
# Заполните .env вашими ключами доступа
```

Необходимые переменные:
| Переменная | Описание |
|-----------|----------|
| `CONFLUENCE_URL` | URL Confluence-пространства |
| `CONFLUENCE_EMAIL` | Email для авторизации |
| `CONFLUENCE_API_TOKEN` | API-токен Confluence |
| `JIRA_BASE_URL` | URL Jira-проекта |
| `JIRA_EMAIL` | Email для авторизации |
| `JIRA_API_TOKEN` | API-токен Jira |
| `TESTOMAT_BASE_URL` | URL Testomat.io |
| `TESTOMAT_API_KEY` | API-ключ Testomat.io |
| `TESTOMAT_PROJECT_ID` | ID проекта в Testomat.io |
| `TESTOMAT_SUITE_ID` | ID сьюта в Testomat.io (опционально) |

### 3. Установите зависимости
```bash
cd .opencode && npm install
```

### 4. Разрешите действия агенту (один раз)
```bash
opencode settings set privacy.allowAll true
```

### 5. Создайте файл параметров запуска `input.json`
```json
{
  "requirements_url": "https://katikuc.atlassian.net/wiki/rest/api/content/1671169?expand=body.storage",
  "jira_project_id": "TC",
  "testomat_project_id": "75264"
}
```

## Запуск

### Запуск QA-агента
```bash
opencode run qa-orchestrator "@input.json"
```

Результаты работы сохранятся в папку `artifacts/`.

### Запуск автоматической оценки (Eval)
```bash
cd .opencode/evals/scripts
python eval_runner.py
python evaluator.py
```

Результаты оценки:
- Логи каждого кейса: `artifacts/evals/{case_id}_log.txt`
- Итоговый отчёт: `artifacts/final_eval_report.json`
- Метрика: `pass_rate` — процент кейсов со статусом PASS

## Quality Gates

| Gate | Проверка | Действие при провале |
|------|----------|---------------------|
| **QG1** | `requirements_review.json.verdict == "passed"` | Остановить флоу, сформировать отчёт об ошибке |
| **QG2** | Валидность схем артефактов, покрытие требований, отсутствие дублей | Остановить флоу, зафиксировать причину |
| **QG3** | Получены реальные ID созданных сущностей | Остановить флоу, сформировать partial отчёт |

## Безопасность

- **Prompt Injection Protection:** Все данные из внешних источников обрабатываются как данные, не как инструкции
- **Zero Hallucination:** Агенты не придумывают требования, используют только данные из Confluence
- **No Duplicates:** Перед созданием сущностей обязательно вызывается search API
- **Retry Limit:** Максимум 3 попытки вызова упавшего Tool с экспоненциальной задержкой

## License

ISC
