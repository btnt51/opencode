# 4-042 / M3.07.r03 v2.0

FR-R01. До вывода previous_response_not_found вызывает один полный повтор на том же сокете без previous_response_id. Полный input содержит предыдущий User, завершённый Assistant и новый User. Один logical Step, два physical Attempts.

FR-R02. При websocket_connection_limit_reached до вывода предыдущий сокет закрывается, такой же полный повтор идёт по новому. Успех заканчивается completed с точным текстом.

FR-R03. Повторный отказ завершает execution ошибкой, третьей отправки и generic scheduled retry нет. Десять scheduled recoveries проверены отдельным библиотечным случаем.

FR-R04. Ошибки доступа и политики и обычные HTTP ошибки не активируют полную переотправку. Явный rejection после partial text завершает execution и сохраняет видимый текст.

Исполняемый commit f1e1a0d7a17610b4cc1a6d59924768ce919d68d1, SHA-256 906305754570043f98a74115fa7519a21245613f8706d13c060b72b668122fe0. Test revision 5153c90b6f46e35fd5fb6bee840e18a9d51b3e4c. Новые production и test изменения для истории не требуются.

Публичная поверхность: native HTTP serve, явный openai-responses-ws, logical, none, maxSteps=1, loopback provider. Команды session.create, session.prompt, session.awaitIdle, session.history, session.interrupt, close. Существующие selectors test_checkpoint.CheckpointTests.test_checkpoint_rejection_retries_full_once и test_checkpoint.CheckpointTests.test_nonrecoverable_errors_and_cancellation. Координатор запускает python3 -m unittest -v с этими selectors и frozen бинарником/host, новых тестов не писать.
