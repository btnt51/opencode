# E6-A7 A56 v1.1 · M5.10.r.skill.list.finalizer

A56-R1–R2. Только effect. До сбоя два успешных чтения, маркеров нет. Затем сценарий A54-R1–R3. После failed ждать снятия RPC до 5 секунд, допуская промежуточный успешный ping.
Операции yield* ctx.skill.list(), yield* ctx.skill.transform(syncCallback), yield* ctx.skill.reload(), yield* registration.dispose. Полный ответ {location,data}, reload возвращает undefined. A56-R3. Владелец здорового RPC активен до закрытия, один маркер после, EOF и выход 0.
 Два плагина с разными навыками и RPC. До сбоя проверить обе записи и RPC. Вторая регистрация виновника по сигналу добавляет частичный навык и бросает исключение. Проверить факт вставки.
A56-R2. Здоровый вызывает yield* ctx.skill.reload(), получает undefined. У виновника state.status="failed", state.error="Plugin disabled after skill.transform failed. Check server logs for details.". После отключения RPC виновника недоступен, Original возвращает type="rpc.unavailable", Rust CLI — CALL_FAILED. Здоровый RPC доступен. Два чтения без обоих вкладов виновника, остальные записи сохранены. Повторный reload меняет content здоровой записи на "second" без дубликата.
A56-R3. До закрытия счётчики cleanup виновника и здорового равны 1 и 0, после закрытия 1 и 1.
A56-R4. Отдельно проверить Original для двух Effect-плагинов. Пробел в наблюдениях — A54 установил очистку владельца и снятие RPC только для Promise. Проверить те же эффекты и точную ошибку после ожидания.

Зависимость M5.10.r000.

- Продукт rust/target/seq-refactor-worktree, epic-six. rust/bridge-host/sdk.ts:291,439–447,632,722–732,819–832 и main.ts:411–412. Плагинный контекст получает домен навыков SDK. Отдельная операция skills.list возвращает сокращённые записи вне задания.
- К по 0cb1d0f04eade50562487292f53f5146cb07734d в packages/ — schema/src/skill.ts:26–34, protocol/src/groups/skill.ts:9–12, plugin/src/{promise,effect}/skill.ts:6–17, plugin/src/promise/adapter.ts:503–507, core/src/plugin/host.ts:484–497, core/src/skill.ts:122–175, core/src/state.ts:191–270, core/src/plugin.ts:65–75, core/test/skill.test.ts:122–154.
- Н — specs/evidence/rust-m0r2-plugin-success/domain-v232/{qualification.json,runtime36/result.json#/gates/0,fixture34.ts.gz:176–200,444–468}. Приняты чтение, повторное применение и снятие в обоих режимах. Сбой навыка этим наблюдением не подтверждён.
Только при подтверждённом расхождении разрешена коррекция rust/bridge-host/sdk.ts и необходимая адаптация rust/bridge-host/main.ts. Не менять Core, Original, тесты, документы. При совпадении изменений продукта не требуется. Координатор проверяет CLI, изоляцию M4, типы, Cargo и регрессии.

Для list и reload область владельца SC.PLUGIN. Для transform SC.TRANSFORM, см. наблюдения 6-012.agent.transform.scope/original-02. Для сбоя Promise см. A54, Effect с A60 см. A56.

Уточнение A56. В Original и Rust активировать виновника первым, здорового вторым. Проверить порядок записей. После editor.add(partial) подтвердить через editor.get(partial.id) фактическое содержимое до исключения. Первым действием после сбойного reload прочитать список без ожидания очистки. Уже тогда оба вклада виновника отсутствуют. Затем проверить статусы, RPC и маркеры. После следующего reload снова проверить failed с прежним сообщением, active, доступный здоровый RPC и недоступный RPC виновника. Для нового порядка и раннего чтения нужны отдельные наблюдения Original.
Дополнительно сверить packages/core/src/state.ts:191–213,222–269 и skill.ts:122–152,173–175.
