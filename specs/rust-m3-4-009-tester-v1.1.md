# Публичное задание 4-009 / M3.05.r04 v1.1

LP-R01. Одна Session ID имеет одно исполнение; параллельный resume присоединяется. Переиспользовать принятое наблюдение 4-002.
LP-R02. При штатном resume сессия сохраняет исходную Location A.
LP-R03. Повторный запуск с той же базой и явным другим --directory B выдаёт DIRECTORY_MISMATCH до provider request. Затем reopen с A успешно выполняет сохранённый input той же Session.

Сначала вернуть план. Два собственных временных каталога A/B, локальный provider, tools disabled. Через обычный V2 POST /api/session и POST /api/session/{sid}/prompt с {id,text,resume:false} проверить admission, Location и ноль вызовов провайдера. Штатно закрыть процесс. Открыть тот же профиль с B, проверить ошибку и ноль вызовов. Открыть с A, вызвать explicit resume для того же Session ID, дождаться успешного terminal/idle, проверить исходный ID/text, Location и пустой inbox. БД не редактировать и не читать. Наблюдается один supported local placement; время internal lookup отдельно проверяет координатор.

Рабочая копия /home/btnt51/ai/opencode/rust/target/continuation-worktree. Разрешены публичные тестовые fixtures в rust/e2e, в частности test_tui_mvp.py и test_m3a_recovery.py, а также операционные правила /home/btnt51/ai/opencode/.opencode/skills/unit-tests/SKILL.md. Новый тест, если нужен, в rust/e2e/tests/m3-session-location. OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST указывают на абсолютные пути. Live запуски проводит оператор.
