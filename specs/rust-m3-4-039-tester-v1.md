# 4-039 / M3.20.r02. Публичный контракт v1

Сначала вернуть план. Временный профиль, локальный провайдер, удерживающий запрос до отправки первого байта, собственные группы процессов. Перед повторным открытием БД подтвердить гибель владельца и exit -SIGKILL.

- CD-R01. V2 POST prompt {id,text,metadata,resume:false} возвращает 200. Один pending, User и обращения к провайдеру отсутствуют. После kill и reopen тот же pending. Явный resume даёт одного исходного User со всеми полями, успешное исполнение и пустой inbox.
- CD-R02. Обычный prompt в managed-профиле. Удерживать первый запрос до ответа. До сигнала наблюдать одного исходного User и пустой inbox, ноль байтов ответа провайдера и отсутствие завершённого исполнения. Открыть тот же профиль с managed без повторной admission.
- CD-R03. Дождаться recovered request, отпустить успешный ответ и дождаться terminal. ID/text/time исходного User сохраняются, дублей нет, inbox пуст. Штатное отдельное сообщение о восстановлении допустимо.
- CD-R04. Открытие после terminal сохраняет одного User и не вызывает модель вновь.

Абсолютный корень разрешённых публичных test helpers — /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e. Использовать test_tui_mvp.py, test_m3a_recovery.py, tests/m3-admission-crash и tests/m3-crash-owned-work. Регрессии: CrashRecoveryTests.test_sigkill_after_admission_ack_preserves_one_pending_item и RecoveryTests.test_defaults_are_inert_and_managed_recovery_records_notice. Запись только под rust/e2e/tests/m3-delivery-crash. Координатор запускает тесты с OPENCODE_RUST_BIN, OPENCODE_BRIDGE_HOST, OPENCODE_BUN. Фактический --restart-recovery managed на обоих запусках CD-R02/03, tools отключены.
