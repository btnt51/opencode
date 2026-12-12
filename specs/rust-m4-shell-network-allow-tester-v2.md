# 5-020 / M4.09.r01 — публичный контракт v2

Сначала отправить план. Меняется только тест в `rust/e2e/tests/shell-network-policy/`. Использовать публичный JSONL Agent API и тестовый shell transport. Координатор предоставляет исполняемые файлы и изолированное пространство имён, где `10.77.0.1/32` назначен единственному интерфейсу lo, без маршрута по умолчанию.

**NETALLOW01.** Upstream слушает `10.77.0.1:OWNED_PORT`. Native стартует logical shell с `--shell-network-policy ABS_JSON` и `{"allow":[{"host":"10.77.0.1","ports":[OWNED_PORT],"private":true}]}`. Local provider выдаёт согласованную команду одного GET на `http://10.77.0.1:OWNED_PORT/`. Upstream получает один GET. Native stdout ровно `PB_ALLOWED\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false.

**NETALLOW02.** В запросе fixture команда передаёт собственный идентификатор сетевого namespace из публичного OS readback. Upstream получает его, а тест сравнивает со своим namespace. Координатор связывает наблюдение с фактически включённым broker/relay. В отдельном runtime с недоступным broker валидный профиль возвращает structured tool error `NETWORK_POLICY_UNAVAILABLE`, tool.started отсутствует, контрольный файл не создан. Неверный документ или несовместимый tool mode дают INVALID_ARGUMENTS до READY.

**NETALLOW03.** Сопоставить результат и call ID в завершении, истории и втором provider request. `NET_DONE` виден после двух запросов. Capture сохраняется до assertions и не скрывает первичную ошибку. Проверить закрытие agent, endpoint/provider, pipes/readers. Координатор проверяет завершение shell/broker/namespace и выполняет все runtime проверки. Tester выполняет AST/static checks.
