# 5-023 / M4.09.r04 — реализация v1

Кандидат `f38e2c13fd`. При совпадении поведения правки production не нужны.

**REDIRECT01.** Внешний fixture namespace содержит только lo `10.77.0.1/32` и не имеет default routes. Policy разрешает только initial port. Owned HTTP server на этом порту отвечает на GET `/start` статусом 302, Location `http://10.77.0.1:DENIED_PORT/final` и пустым телом. Отдельный denied listener считает TCP accepts и HTTP requests. Стандартный urllib клиент с автоматическим proxy следует 302. Сохранить последовательность attempted GET с exact URLs и один redirect callback. Полностью сохранять стандартные реализации HTTP/redirect handlers. Затем ожидается peer close/reset без HTTP response. Ноль TCP accepts и HTTP requests у denied listener. Timeout и setup/protocol failure не засчитываются.

**REDIRECT02.** Stdout ровно compact JSON `{"redirects":1,"attempted":["INITIAL_URL","DENIED_URL"],"denied":true}` и конечный LF, с literal URLs. Stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Идентификатор вызова и содержимое совпадают в completion, истории и втором provider request. За двумя requests виден `NET_DONE`. Сохраняются same-Session followup assertions 5-021.

**REDIRECT03.** До assertions записать фактический 302/Location, порядок запросов, отказ, оба listener counts, отдельный network namespace и исходы cleanup. Первичная ошибка сохраняется при сбое capture/cleanup.

Принятый M0.58.r03 покрывает отдельные allowed и denied GET, M0.58.r04 покрывает relay cancel. Предыдущие наблюдения не содержат фактического 302 с попыткой follow. Выполнить один узкий запуск pinned Original `Sandbox.command` с неизменёнными broker/relay/bwrap, используя проверенный bootstrap и установленные зависимости. Закрепить source, fixture и lifecycle. Затем подтвердить тот же случай Native и предыдущие сетевые регрессии. Tester owns focused test under `rust/e2e/tests/shell-network-policy/`. Обязательны canonical check и ревью.
