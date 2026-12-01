# Задание исполнителю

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

Разрешены только specs/rust-m2-operation-inventory.json и specs/rust-m2-operation-inventory.md в основном дереве. Описать опции запуска с ограничениями, условиями и значениями по умолчанию, контракты команд, ошибки, изменение состояния и инициирование выполнения. Документировать точные схемы или дать именованные ссылки на точные определения для составных результатов. Развести объёмы M2 и расширений. Проверять по зафиксированному дереву rust/target/continuation-worktree, в частности rust/cli/src/{main.rs,agent.rs,agent/execution.rs,serve.rs} и handlers forms, permissions, instructions; использовать версионные публичные спецификации этого дерева. Зафиксировать используемые bridge inputs и идентифицировать сборку по SHA-256 нового release в rust/target/release/opencode-rust основного дерева. Координатор передаст SHA после сборки. Тесты, брифы, реестр, рабочие изменения других задач принадлежат другим ролям. Текущая задача документальная.

## Уточнение 1.2 для INV03–05

При отключённых permissions команда permission.saved.list в JSONL и в POST /experimental/m2/command возвращает связанный с id отказ PERMISSION_DISABLED; статус экспериментального POST равен 400. В публичном permission annex формулировка HTTP 501 относится к перечисленным там /api/... adapters и их формату ошибок. Два pending list при выключенном профиле возвращают пустой список; для /api/session/{sessionID}/permission применяется документированная проверка сессии. Указать обе поверхности и границу исходной формулировки. Ни одно изменение продукта не входит в эту историю. Проверять значения, типы и имена полей, а не формулировку русских или английских описаний, порядок ключей или пробелы. Обработчики тестовой оснастки завершают дочерние процессы, закрывают pipes и освобождают временный профиль с ограничением времени даже при отказе.

## Поправка 1.3. Сохранение полей публичных команд

INV01. Установленный прежний кандидат 9b7bd37558cbf7a59f4e29d3ade2e280ffa44cdb и результаты прежних попыток являются историей. Для окончательной квалификации координатор фиксирует исправленную production-ревизию, собирает неизменённые tracked inputs и публикует хеши исполняемого файла и bridge.

INV06. В POST /experimental/m2/command передаются задокументированные поля session.create (plugins/permissions), форм (title,fields,metadata,formID,answer), permission (projectID,savedID,requestID,action,resources,save,metadata,source,decision,message) и действующих команд Instructions и сессии. Вложенные данные и ошибочные значения сохраняют контракт операции. INV07. Аутентификация, media type, корректная корреляция, лимит 1048576 байт HTTP body включительно, дедупликация и публичные коды сохраняются. Повтор известного item внутри лимита игнорирует слишком большие/невалидные замены. Новый слишком большой text отклонён. Body в 1048577 байт отклоняется до парсинга. Не уменьшать границу на длину внутреннего конверта. Существующее представление Unicode/JSON для Instructions/history сохраняется. INV08. Для отключённого контроля экспериментальный POST возвращает 400 и связанный с id PERMISSION_DISABLED; /api adapter сохраняет собственную 501-форму. Провайдер в этом тестовом профиле не вызывается.
Исполнитель production владеет только rust/cli/src/serve.rs в rust-continuation. Автор каталога отдельно владеет двумя inventory artifacts. Оба используют тот же контракт. Передавать только поля, документированные для данной операции, сохранять обработку неизвестных и опциональных полей и точных граничных retry. Учитывать байты дополнительной внутренней кодировки. Точечные Rust-проверки, retained HTTP suite, затем независимая публичная проверка и ревью.

Условия проверки v1.3, попытка 7. В temp profile обеспечить node_modules/effect как ссылку на переданный публичный установленный пакет OPENCODE_TEST_EFFECT_ROOT. Для оператора Bun допускается wrapper exec bun --no-install --no-env-file с передачей аргументов. Ограничение ожидания session.create с plugin instance — 90 секунд, включая startup/cleanup; оно относится к оснастке. Сохранить строгий результат {sessionID}, а pluginSelection проверять в истории.
