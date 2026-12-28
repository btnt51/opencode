# E6-A7 A53 v1.1 · M5.09.r.skill.list.transform-order · Promise V2

Сохранить ответ ctx.skill.list() с location.directory открытого каталога и упорядоченным массивом data. В синхронном callback ctx.skill.transform добавить через editor.add запись {id:"dc-skill",name:"DC Skill",path:"/tmp/dc-skill/SKILL.md",content:"fixture content"}.
A53-R1. Два чтения показывают одну точную запись после исходных без обязательных description и autoinvoke. Чтения сами не повторяют callback.
A53-R2. await ctx.skill.reload() даёт undefined, повторяет callback, чтение сохраняет состав и порядок без дубликата. После await registration.dispose() и reload исходный список восстановлен, снятый callback больше не вызывается. Не фиксировать число вызовов при запуске.
A53-R3. Снятие регистрации не завершает владельца. Один маркер финализации владельца после закрытия, EOF и успешный выход CLI.

Сначала отправить план. Plugin,Rpc из @opencode/plugin, Schema из effect, Skill из @opencode/schema/skill, Location из @opencode/schema/location. Использовать Schema.decodeUnknownSync(Skill.Info) для типизации записи и Location.response(Schema.Array(Skill.Info)) для полного ответа. Без подавлений типов.
Запись только в rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/ — test_a53.py, a53*.ts. Доступны публичные тестовые примеры A37, A41, A45, driver.settings, Bridge, session, finalizer_markers. Не читать продукт и зависимости. CLI opencode-rust bridge --bun ABS --host ABS, JSONL instance.open(directory,mode="promise",plugins=[ABS]), rpc.call(instance,rpcID,method,input={},timeoutMs=10000), instance.dispose(instance), close. Временные профили, ограниченные ожидания. Координатор запускает из rust/e2e python3 -m unittest discover -s tests/agent-context -p 'test_a53.py' -v и проверку типов Bun.

Уточнение A53. В исходном, преобразованном, повторно загруженном и восстановленном списках ровно один элемент с id="zz-control", полное значение равно ожидаемому.
Сначала план. Разрешены прежние тестовые файлы строки и используемые ею публичные фикстуры навыков.
