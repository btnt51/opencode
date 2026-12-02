# 4-007 / M3.05.r02 v1.1 — объединение обычных prompts

CW-R01. Штатный V2 POST /api/session/{sid}/prompt с {id,text} при активной той же Session принимает последовательно новые prompts с default steer/auto-resume. Повтор ID возвращает исходный admission с прежним payload и не дублирует wake.
CW-R02. Два prompt, принятые при удержанном первом provider request, доставляются в порядке приёма за один continuation. Суммарно два запроса модели, один период владения этой Session. Ввод каждого пользователя встречается однократно.
CW-R03. GET message в порядке asc показывает исходного User, первый ответ Assistant, двух следующих User и ответ продолжения Assistant с собственным текстом. Публичный SSE доставляет каждый ID. Native history и пустой inbox согласованы. Лишний пустой wake после idle не вызывает модель.
CW-R04. Публичный Coordinator объединяет active wake intents, Input включает Steer, drains последовательны с одним started/settled. Сохранить явно установленные межсессионные capacity/conflict/legacy правила.

Владеющие production paths во вложенном worktree: rust/cli/src/tui_api.rs, agent/execution.rs, agent.rs, agent/projection.rs, при реальной необходимости session_execution.rs. Проверить два независимых глобальных active guards. promoted_event уже прикладывает _users для всего batch. V2 native_event сейчас держит один assistant span на execution. Проверить выделение завершённых шагов и их проекций при реальных двух prompts. Не ослаблять проверку согласованности старых профилей при reconcile_history. Протокол генератора клиента не изменяется.

Эталон Session.prompt в закреплённом 2.3.2 — packages/core/test/session-runner.test.ts, case «coalesces multiple active steering prompts into one continuation step». Прямой runtime selector использован из-за отсутствия наблюдения этого сочетания в 4-002/M3C. Проверить retained Coordinator, scope, TUI и стандартные Rust и root проверки.
