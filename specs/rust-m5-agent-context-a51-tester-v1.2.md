# E6-A6 A51 v1.2 · M5.10.r.editor.command.add.scope

Первый сценарий оставить через bridge без storage. Второй выполнить с тем же a51.ts через настоящий HTTP-сервер. Пример запуска и остановки — rust/e2e/tests/plugin-rollback/test_plugin_rollback.py, методы start_product, request, location_query, check_rpc_case, close_product.

Запускать opencode-rust serve --port 0 --db ABS --directory ABS --base-url http://127.0.0.1:UNUSED --model fixture-unused --bun ABS --host ABS --tui-compat on --tool-policy none --max-steps 1 --plugin-mode effect --plugin ABS/a51.ts. Отдельные временные HOME, XDG, TMPDIR, OPENCODE_CONFIG с {}, случайный OPENCODE_RUST_HTTP_TOKEN. Дождаться JSON-события ready с URL на loopback.

POST /api/rpc/fixture.agent-context.a51/{method}?location%5Bdirectory%5D=ENCODED_DIR, Basic opencode:TOKEN, JSON {"input":{}}, успех HTTP 200 и {"output":...}. Ограниченно ожидать доступность RPC при старте. Повторить все проверки A51 через baseline, before, inside, read, checks, reload. Проверить непустые массивы положительных результатов Map и отсутствие execute. Завершить POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}, ожидать HTTP 200, выход 0, EOF и один маркер владельца. При сбое гарантировать остановку процессов. Прежние границы файлов и запуск проверок координатором сохраняются.
