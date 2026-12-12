# 5-023 / M4.09.r04 — публичный контракт v1

Сначала представить план. Изменяемая область — тест `rust/e2e/tests/shell-network-policy/test_shell_network_policy.py`. Переиспользовать Agent/provider, counted listeners и cleanup. Координатор предоставляет исполняемые файлы и namespace только с lo `10.77.0.1/32` без default routes.

**REDIRECT01.** Profile разрешает только initial port. Его HTTP server отвечает на GET `/start` статусом 302, пустым телом и exact Location `http://10.77.0.1:DENIED_PORT/final`. Denied listener находится на другом owned порту. Обычная обработка redirect и automatic proxy urllib сохраняются. Допустима запись стадий посредством стандартных HTTP/redirect handlers с вызовом исходной реализации. Проверить один initial GET и отданный 302, один redirect callback, попытки двух GET по обоим URL в заданном порядке. Следующая попытка завершается peer close/reset без ответа. У denied listener ноль TCP accepts и HTTP requests. Setup/connect failure или timeout не свидетельствуют об отказе.

**REDIRECT02.** Stdout ровно `{"redirects":1,"attempted":["INITIAL_URL","DENIED_URL"],"denied":true}` с literal URLs и LF. Stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Completion, история и второй provider request имеют тот же call ID и точный result. Два requests и `NET_DONE`. Сохраняются существующие followup assertions manual denial.

**REDIRECT03.** Записать actual 302/Location, порядок и методы попыток, причину отказа, listener counts, namespace и cleanup. Primary failure сохраняется при сбоях capture/cleanup. Координатор запускает Native и отдельный Original case. Tester запускает статическую проверку и compile пробного кода. Все предыдущие сетевые проверки сохраняются.
