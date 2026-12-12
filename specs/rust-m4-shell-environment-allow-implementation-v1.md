# 5-024 / M4.11.r01 — реализация v1

Кандидат `37d5e5dd5e`. Один контрольный случай разрешённого `LANG=C.UTF-8` для явно выбранного restricted subprocess. При совпадении поведения правки production не нужны.

**ALLOWENV01.** В owned loopback fixture запустить Agent с текущим Linux `--shell-network-policy` и per-process окружением `LANG=C.UTF-8`. Настоящий model shell call запускает `/usr/bin/python3 -c`, читает только LANG и проверяет точное значение. Дополнительно проверяет различие command и fixture namespace. Stdout ровно `C.UTF-8\n`, stderr пустой, exit0, signal null, timedOut/cancelled/truncated false.

**ALLOWENV02.** Установить LANG при exec owned Agent. Внешний controller запускается с `LANG=C`, которое сохраняется до запуска, после выполнения и после cleanup. Контракт ограничен per-process запуском и фактическим restricted child. Явно запрошенный stdout сохраняется в обычном результате tool.

**ALLOWENV03.** Совпадают call ID и содержимое в completion, истории и втором provider request. Два requests и `NET_DONE`. Снять fixture snapshots, подтвердить сохранность, ноль listener requests и штатное закрытие owned shell/agent/provider/broker/relay. Capture и cleanup сохраняют первичную ошибку.

Эталон M0.57.r04 attempt2 и принятый `runtime-attempt2-child.log` фиксируют `safe-lang=yes` из фактического bwrap child при `LANG=C.UTF-8`. Привязка safe allowlist и сборки соотнесена с pinned Original. `PATH` в принятом наблюдении был прочитан в command options. Новый Original запуск для LANG не нужен. Native trusted env 5-006 хранится отдельно.

Tester owns focused test under `rust/e2e/tests/shell-network-policy/`. Обязательны реальный Native, сохранённый restricted корпус, применимый проверенный trusted shell, canonical check и ревью. Credential denial и redaction остаются отдельными случаями.
