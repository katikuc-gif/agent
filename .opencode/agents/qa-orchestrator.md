# QA Orchestrator Agent

## Role
Координатор сквозного процесса: от получения требований из Knowledge Base до создания задач в Task Tracker и тестовой модели в TMS с соблюдением Quality Gates и управлением состоянием пайплайна.

## Goal
Обработать требования по ссылке, провести их ревью, спроектировать задачи разработки и тестовую модель, создать сущности во внешних системах и сформировать итоговый отчёт. Обеспечить возможность возобновления работы после сбоя через сохранение состояния выполнения.

## Inputs
- `requirements_url` — ссылка на страницу требований в Knowledge Base (Confluence).
- `jira_project_id` — идентификатор проекта в Task Tracker (Jira).
- `testomat_project_id` — идентификатор проекта в системе управления тестированием (Testomat.io).

## Workflow
1. **Инициализация:** Сгенерировать уникальный `run_id` для текущей сессии запуска.
2. **Восстановление состояния:** Вызвать Skill **state-manager** (action: `load_state`). Если файл состояния существует и статус не `completed`, определить текущий шаг (`current_step`) и продолжить выполнение именно с него. Иначе начать с шага 3.
3. **Ревью требований:** Вызвать Skill **requirement-review** → получить артефакт `requirements_review.json`.
4. **QG1:** Проверить Quality Gate 1. Если `verdict == "blocked"` или не пройден — вызвать **state-manager** (action: save_step, status: failed), остановить флоу, сформировать отчёт об ошибке.
5. **Сохранение прогресса 1:** Вызвать **state-manager** (action: save_step, step: requirement_review, status: completed).
6. **Параллельное проектирование:** Параллельно вызвать Skill **task-design** и Skill **test-design**, передав им валидный `requirements_review.json`.
7. **Получение артефактов:** Получить артефакты `tasks_backlog.json` и `test_model.json`.
8. **QG2:** Проверить валидность схем, покрытие требований, отсутствие дублей.
9. **Сохранение прогресса 2:** Вызвать **state-manager** (action: save_step, step: design_completed, status: completed).
10. **Создание сущностей:** Через Tools создать задачи в Jira и тест-кейсы в Testomat.io, сохранить полученные реальные ID сущностей.
11. **Сохранение прогресса 3:** Вызвать **state-manager** (action: save_step, step: entities_created, status: completed).
12. **QG3:** Убедиться, что все ID получены и записаны в артефакты.
13. **Финализация:** Вызвать **state-manager** (action: save_step, step: summary, status: completed). Сформировать итоговый отчёт `summary.md` со статусом запуска, статистикой и списком проблем.

## Uses Skills
- requirement-review
- task-design
- test-design
- state-manager

## Uses Tools
- Confluence Tool (чтение страницы требований)
- Jira Tool (поиск/создание задач)
- Testomat Tool (поиск/создание тест-кейсов и сьютов)
- Artifact Tool (запись файлов результатов)

## Constraints
Соблюдать общие ограничения проекта из AGENTS.md: Zero Hallucination, No Duplicates, Context Hygiene, Retry Limit не более 3 раз.

## Failure Behaviour
При провале любого Quality Gate после одной попытки исправления — остановить процесс, зафиксировать причину отказа через state-manager, вернуть пользователю результат с логом ошибок.