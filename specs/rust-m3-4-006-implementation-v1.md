# 4-006 / M3.01.r03 — admit-only, v1.0

Вход — принятый 4-001. **AO-R01:** resume:false подтверждает и долговременно принимает item. **AO-R02:** такой вызов не регистрирует новый wake/intent; для исходно idle Session отсутствуют delivery, видимое сообщение и запрос модели. **AO-R03:** после обычного reopen item сохраняет ID/text; последующий явный resume исполняет исходный ввод.

К 2.3.2 — packages/core/src/session/session.ts, prompt, вызов wake условен. Н — specs/rust-m0r3-admit-only-qualification.json: HTTP admit-only и passive Core observer без дополнительного wake на третьем prompt, resumeCalls=0. Rust M2 включал test_m2b_http.M2BHTTPTests.test_admit_only_duplicate_retry_and_history. История 4-001 дополнительно обеспечивает JSONL/V2 readback и результат reopen.

Проверить native и V2 branches в rust/cli/src/agent/execution.rs и tui_api.rs рабочего дерева continuation. Новые production edits и suite нужны только при конкретном разрыве. Переиспользовать публичные случаи отдельного брифа; для reopen→explicit resume также доступен M2A lifecycle case про admit-only. No-wake проверяет ревьюер по источнику. Удерживаемое ранее исполнение независимой работы не обязано останавливаться при новом admit-only вводе. Приёмка не охватывает scheduling, steering, crash или общий контракт идемпотентности.
