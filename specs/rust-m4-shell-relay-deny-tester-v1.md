# 5-021 / M4.09.r02 — публичный контракт v1

Сначала представить план. Изменяемая область — тест в `rust/e2e/tests/shell-network-policy/`. Переиспользовать публичный shell fixture, сохранить проверки 5-020. Координатор предоставляет исполняемые файлы, bridge entrypoint, project/artifact paths и изолированный namespace только с lo `10.77.0.1/32` без маршрута по умолчанию.

**RELAYDENY01.** Два owned listener используют разные порты на `10.77.0.1`. Profile включает только allowed port. Провайдер вызывает shell с обычным HTTP/1.1 GET через configured proxy к другому owned listener. Запрос использует absolute-form URL и совпадающий Host. После соединения и полной отправки ожидается EOF или reset и ноль response bytes. Ошибка connect/send, timeout или другая exception считаются ошибкой теста. Ноль TCP accept и HTTP requests у каждого listener.

**RELAYDENY02.** Stdout ровно `DENIED\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Результат и call ID совпадают в completion, истории и втором provider request. За двумя запросами виден completion. Свежий prompt с новым ID в том же агенте и Session приносит `NEXT_DONE` за один дополнительный provider request.

**RELAYDENY03.** Сохранить connect/send/receive, namespace readback, счётчики и fixture snapshots до assertions. Очистка проверяет закрытие агента, listener threads/sockets и readers/pipes. Ошибка записи или очистки не скрывает первичную. Координатор проверяет runtime witness, закрытие relay/broker и namespace. Tester запускает AST и static checks.
