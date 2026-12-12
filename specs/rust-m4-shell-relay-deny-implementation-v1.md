# 5-021 / M4.09.r02 — реализация v1

Кандидат `b853ae3146`, checkout `rust/target/seq-refactor-worktree`. Производственный код менять только при обнаружении расхождения.

**RELAYDENY01.** Внешний fixture namespace содержит только lo с `10.77.0.1/32`, маршрута по умолчанию нет. Два owned listener используют разные порты. Действующая политика `{"allow":[{"host":"10.77.0.1","ports":[ALLOWED_PORT],"private":true}]}` включает только allowed port. Shell отправляет нормальный HTTP/1.1 GET в absolute form к запрещённому порту через configured relay с совпадающим Host. После установленного соединения и полной отправки relay закрывает его без ответа. EOF либо reset допустимы. Ошибка connect/send или timeout не свидетельствуют об отказе политики. Оба listener фиксируют ноль TCP accept и HTTP requests.

**RELAYDENY02.** Успешный probe возвращает точные stdout `DENIED\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Идентификатор вызова и содержимое в completion, истории и втором provider request совпадают. Два запроса приводят к fixture completion. Отдельный prompt с новым ID в том же агенте и Session даёт `NEXT_DONE` за один следующий provider request.

**RELAYDENY03.** Сохранить стадии connect/send/receive, подтверждение отдельного namespace, реальные broker/relay и listener counts, снимки fixture, подтверждённую очистку. Все процессы и соединения закрываются в исходном scope.

К-основание — совпадающий pinned `SandboxNetwork`. Правило host и port проверяется до dial, числовой адрес не требует DNS. Н-основание — принятый M0.58.r03 `projection.json` и `proxy-boundary.ts` с blocked GET на том же owned lo и другом порту, listener count0. M0.58.r02 отдельно подтвердил zero response bytes и DNS для controlled unmatched CONNECT. Достаточно сверить исходники и привязки M0.58.r03, повтор Original не требуется.

Tester owns focused test under `rust/e2e/tests/shell-network-policy/`. Обязательны focused case, 5-020 allow/guard, canonical check и ревью. CONNECT, proxy variables, redirect и среда вне изолированного fixture остаются отдельными случаями.
