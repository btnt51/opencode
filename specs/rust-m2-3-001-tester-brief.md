# Публичное задание тестировщику

Версия 1.1 · M2.01.r01 · 3-001

INV01. Кандидат Linux ARM64 — 9b7bd37558cbf7a59f4e29d3ade2e280ffa44cdb. Зафиксировать SHA-256 исполняемого файла и bridge.
INV02. Каталог содержит agent, serve и экспериментальные POST /experimental/m2/command и GET /experimental/m2/events, публичные команды, включая расширения, и условия их активации. V2 HTTP, инструменты провайдера, операции bridge и live harness выделены как отдельные интерфейсы.
INV03. Используются m2a/2, m2b/2 и принятые публичные дополнения. session.interrupt возвращает {interrupted:boolean}. session.resume и session.wake способны начать выполнение.
INV04. specs/rust-m2-operation-inventory.json содержит schema_version:1, task_id:"M2.01.r01", candidate, launches, routes, commands, exclusions, unresolved. В каждой команде — op, inputs, result, errors, activation, durability, execution, contracts, scope. Для входов нужны тип, обязательность и defaults.
INV05. Полнота проверяется независимо. Recognition smoke через оба интерфейса использует временный профиль без внешнего inference. История устанавливает только перечень операций.

Публичные команды (32):
close, session.create, session.prompt, session.resume, session.history, session.interrupt,
session.enqueue, session.steer, session.drain, session.inbox.list, session.inbox.cancel, session.inbox.update, session.wake, session.awaitIdle, session.execution.active, session.execution.isActive,
form.list, session.form.list, session.form.create, session.form.get, session.form.reply, session.form.cancel,
permission.saved.list, permission.saved.remove, permission.request.list, session.permission.list, session.permission.create, session.permission.get, session.permission.reply,
session.instructions.entry.list, session.instructions.entry.put, session.instructions.entry.remove.

Сначала прислать план. Владение — только rust/e2e/tests/m2-operation-inventory/** в основном дереве. Читать только публичные контракты, JSON-каталог и свои файлы. Стандартная библиотека Python. Переменные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST задают CLI запуска. Из rust/: python3 -m unittest discover -s e2e/tests/m2-operation-inventory -p 'test_*.py'.

Проверить поля и идентичность кандидата, уникальность и точные множества, классификацию, входы и результаты. Для каждого транспорта отдельные временные каталоги и локальный тестовый провайдер со счётчиком запросов. Проверить readiness и режим аутентификации. Создать сессию, проверить empty history/inbox, inactive, active list и idle interrupt. Admit с resume:false и readback; enqueue/update(queue)/cancel/readback. Execution-capable операции с корректными полями отправлять на неизвестный session ID и проверять заявленный результат. Распознавание расширений проверить по опубликованным ошибкам отключённого режима или безопасными read-only командами с документированными аргументами. Включить 401, подключение SSE, неизвестную команду и close/cleanup. Число запросов модели — ноль. Публичный конверт {id,op,...}, ответы {id,ok:true,result} или {id,ok:false,error:{code,message}}.

Публичные материалы: specs/rust-m2a-public-contract.md и дополнение, specs/rust-m2b-public-contract.md и дополнение, specs/rust-m3c-public-contract.md, а также specs/rust-native-form-public-contract.md, specs/rust-native-permission-public-corpus.md и specs/rust-native-instructions-public-contract.md из каталога публичных материалов на предоставленной ревизии. Если сведения недостаточны — направить координатору запрос. При пропуске файла каталога во время написания дождаться его готовности перед проверкой.

## Уточнение 1.2 для INV03–05

При отключённых permissions команда permission.saved.list в JSONL и в POST /experimental/m2/command возвращает связанный с id отказ PERMISSION_DISABLED; статус экспериментального POST равен 400. В публичном permission annex формулировка HTTP 501 относится к перечисленным там /api/... adapters и их формату ошибок. Два pending list при выключенном профиле возвращают пустой список; для /api/session/{sessionID}/permission применяется документированная проверка сессии. Указать обе поверхности и границу исходной формулировки. Ни одно изменение продукта не входит в эту историю. Проверять значения, типы и имена полей, а не формулировку русских или английских описаний, порядок ключей или пробелы. Обработчики тестовой оснастки завершают дочерние процессы, закрывают pipes и освобождают временный профиль с ограничением времени даже при отказе.

## Поправка 1.3. Сохранение полей публичных команд

INV01. Установленный прежний кандидат 9b7bd37558cbf7a59f4e29d3ade2e280ffa44cdb и результаты прежних попыток являются историей. Для окончательной квалификации координатор фиксирует исправленную production-ревизию, собирает неизменённые tracked inputs и публикует хеши исполняемого файла и bridge.

INV06. В POST /experimental/m2/command передаются задокументированные поля session.create (plugins/permissions), форм (title,fields,metadata,formID,answer), permission (projectID,savedID,requestID,action,resources,save,metadata,source,decision,message) и действующих команд Instructions и сессии. Вложенные данные и ошибочные значения сохраняют контракт операции. INV07. Аутентификация, media type, корректная корреляция, лимит 1048576 байт HTTP body включительно, дедупликация и публичные коды сохраняются. Повтор известного item внутри лимита игнорирует слишком большие/невалидные замены. Новый слишком большой text отклонён. Body в 1048577 байт отклоняется до парсинга. Не уменьшать границу на длину внутреннего конверта. Существующее представление Unicode/JSON для Instructions/history сохраняется. INV08. Для отключённого контроля экспериментальный POST возвращает 400 и связанный с id PERMISSION_DISABLED; /api adapter сохраняет собственную 501-форму. Провайдер в этом тестовом профиле не вызывается.
Проверить передачу корректного и ошибочного plugins, явно переданного permissions в отключённом профиле (сессия не создана), включённый permission profile, включая решения/create/get/reply, работу проекта и saved remove. Проверить создание/formID/вложенные данные/metadata/reply/cancel и ошибки форм, Unicode Instructions, прежние exact body/retry и равные correlation IDs. Существующие принятые публичные тесты на те же границы можно запускать без дублирования. Будут предоставлены координатором финальные хеши. Проверять семантические значения и идентификаторы; редакционные формулировки оценивает reviewer.

Условия проверки v1.3, попытка 7. В temp profile обеспечить node_modules/effect как ссылку на переданный публичный установленный пакет OPENCODE_TEST_EFFECT_ROOT. Для оператора Bun допускается wrapper exec bun --no-install --no-env-file с передачей аргументов. Ограничение ожидания session.create с plugin instance — 90 секунд, включая startup/cleanup; оно относится к оснастке. Сохранить строгий результат {sessionID}, а pluginSelection проверять в истории.
