# 5-025 / M4.11.r02 — реализация v1

Кандидат `29f58910c5`. Один запрещённый synthetic environment key. При совпадении поведения правки production не нужны.

**ENVOMIT01.** В owned loopback fixture Agent запускается с текущим restricted profile и argv prefix `/usr/bin/env OPENCODE_TEST_SECRET=owned-synthetic-secret`. Shell проверяет `${OPENCODE_TEST_SECRET+x}` и фактическую изоляцию network namespace. Допустимо только отсутствие ключа. Stdout ровно `secret-absent=yes\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false. Synthetic значение не выводится.

**ENVOMIT02.** Внешний controller не получает key ни до Agent, ни после выполнения или cleanup. В completion, истории и втором provider request совпадают result/call ID. Два requests и `NET_DONE`. Сохраняется положительный LANG из 5-024.

**ENVOMIT03.** До assertions записать явный synthetic launch, свидетельство отсутствия, неизменные fixture snapshots и ноль listener requests. Проверить завершение shell/agent/provider/broker/relay, readers/pipes и namespace. Capture и cleanup сохраняют первичную ошибку.

M0.57.r04 attempt2 и принятый `runtime-attempt2-child.log` фиксируют `secret-absent=yes` из фактического bwrap child при synthetic `OPENCODE_TEST_SECRET` в options. Сравнение pinned Original safe allowlist и Native explicit shell environment подтверждает отсутствие этого ключа. Для Native вход передаётся при exec отдельного Agent, а наблюдение относится к оболочке. История M0.57.r04 сохраняется. Новый Original запуск для этого случая не требуется. Proxy-specific case 5-022 остаётся отдельным.

Tester owns focused test under `rust/e2e/tests/shell-network-policy/`, используя argv-prefix 5-024. Обязательны реальный Native, сохранённый restricted корпус, canonical check и ревью. Redaction относится к 5-026.
