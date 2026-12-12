# 5-033 / M4.06.r04 — реализация v1

Кандидат `a28fdba844c9538da358a71b04f7adc544702c13`. Один owned process group через публичный JSONL Agent и явный logical shell profile из 5-030. Новый вход `shell.stop {shellID}`, успешный result null. После removal прежние get/output возвращают NOT_FOUND. Public PID input отсутствует.

**STOP01.** `shell.create` с timeout 10000 запускает `printf 'READY\n'; (sleep 2; printf 'LEAK\n' > ABS_OWNED_MARKER) & wait`. Перед stop fixture подтверждает running, READY, leader и минимум одного потомка в его группе, с PID/start identities. Stop принимает только opaque handle, передаёт существующему worker stop, ожидает окончательный cleanup и reap лидера. Агент остаётся работоспособным.

**STOP02.** Удалённый handle недоступен через get/output. Те же наблюдавшиеся PID generations перестают выполняться в пределах fixture deadline. Через три секунды после старта процесса позднего marker нет. Project и любые эффекты за пределами owned marker сохраняются.

**STOP03.** Не ослаблять проверку владения при ECHILD. Лидер остаётся unreaped до последнего группового сигнала. Подтверждать успешный removal после teardown worker; сохранить прежний foreground, spawn/status/output и Agent close. Failure cleanup касается только owned handles/processes.

Allowed production paths — `rust/cli/src/agent/shell.rs`, `rust/cli/src/agent/execution.rs`. Реиспользовать текущие Registry и ChildOwner, с typed errors на input boundary. Repeat/unknown-stop acceptance в 5-034.

К-основание — Original DELETE `/api/shell/:id` и Shell owner removal. Н-основание — accepted cancel case `specs/evidence/rust-m4-shell-cancel/attempt-07.json` уже содержит matching active DELETE204, subsequent404, owned descendant и cleanup. Новый Original run для тех же фактов не нужен. Scope ограничен managed Original.

Обязательны focused Native active-stop fixture, spawn/status/output и trusted shell regressions, Rust build/fmt/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-process/test_stop.py`.
