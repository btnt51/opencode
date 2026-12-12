# 5-022 / M4.09.r03 — реализация v1

Кандидат `f610fa6471`. Production changes не нужны при совпадении поведения. Новое наблюдение охватывает стандартный HTTP-клиент с автоматическим proxy и конкурирующими synthetic переменными.

**PROXY01.** Во внешнем namespace есть только lo с `10.77.0.1/32` и нет default routes. Owned allowed, denied и fake-proxy listeners используют разные порты. Текущий shell profile разрешает только allowed port. Agent получает synthetic адрес fake proxy с тестовыми credentials в шести proxy-переменных. В `NO_PROXY` и `no_proxy` включены private fixture host и адрес owned provider `127.0.0.1`. В shell четыре HTTP/HTTPS proxy-переменные равны `http://127.0.0.1:18080`, обе переменные no-proxy пусты, обе all-proxy отсутствуют, synthetic credentials отсутствуют в effective proxy values. Стандартный `urllib.request.urlopen` выбирает proxy автоматически. GET к denied port завершается peer close или reset без ответа. Timeout, невозможность connect и прочие ошибки не служат подтверждением отказа. Denied и fake-proxy TCP accept и HTTP counts равны нулю.

**PROXY02.** Probe печатает ровно `PROXY_DENIED\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Идентификатор вызова и содержимое совпадают в completion, истории и втором provider request. За двумя requests виден `NET_DONE`. Сохраняются принятые same-Session followup assertions 5-021.

**PROXY03.** До assertions записать заданные synthetic/effective переменные, класс и причину закрытия соединения, listener counts и результат cleanup. Первичная ошибка сохраняется при сбое capture/cleanup. Координатор проверяет закрытие всех owned процессов, соединений и namespace.

Использовать принятый M0.58.r03 и `rust/e2e/tests/sandbox-network/proxy-boundary.ts`. Принятое наблюдение Original подтверждает обычный urllib blocked GET, очистку competing proxy env и ноль запросов у blocked/fake listeners. Неизменный `SandboxNetwork` связывает отказ, эквивалентная сборка и измерения фиксируют фактический proxy path. Добавление `127.0.0.1` в parent no-proxy сохраняет отдельно работающий provider нового теста. Проверка effective no-proxy сохраняет исходное ожидание пустого значения.

Tester owns focused test under `rust/e2e/tests/shell-network-policy/`. Найти существующий public test transport относительно текущей рабочей копии. Проверки включают distinguishing case, прежние allow/guard и manual denial, canonical check и ревью. Redirect отдельный случай 5-023.
