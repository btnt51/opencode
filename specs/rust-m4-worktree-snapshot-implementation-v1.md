# 5-027 / M4.13.r01 — реализация v1

Кандидат `1deaba652b`. Один local Git project и один tracked file. В normal logical Agent добавить opt-in `--snapshots true`. Без флага сохраняется обычный профиль. Snapshot metadata доступна в существующем `session.history` у assistant message соответствующего шага как `snapshot:{start:ID,end:ID}`. Она не добавляется в model provider transcript.

**SNAP01.** Owned Git repo содержит tracked `tracked.txt` с `one\n`. Первый logical step вызывает write того же файла с `two\n`. Start/end фиксируют фактический worktree до tool mutation и после неё. ID совпадают с independently computed Git tree IDs и различаются. Снимки не меняют HEAD, index, mode или данные рабочей копии. В worktree остаётся одна ожидаемая правка.

**SNAP02.** Следующий text-only step той же Session имеет равные start/end, оба равны end первого. После natural close/reopen с той же DB/project исходные snapshot IDs читаются из истории. Snapshot objects сохраняются для последующих diff и restore. Readback истории не запускает новые снимки и не меняет файлы.

**SNAP03.** Результат tool и provider continuation коррелированы. Capture выполняется до первого local tool и после окончания всех tool effects данного шага. При невозможности capture выполнение шага остаётся best effort с диагностикой. Отсутствие снимка в данном поддержанном случае означает failure. Capture и lifecycle ресурсы закрываются.

Reference owner — pinned `Snapshot.Service.capture`, `session/runner/step.ts`, и проекция `session/message-updater.ts`. Координатор проверяет одно фактическое Original выполнение с write и text-only continuation, деревья и public history после перезапуска.

Implementation owner меняет только Rust Agent Config, logical step/replay/history и соответствующий Bridge host snapshot path. Переиспользовать существующий `Snapshot.Service` через location-scoped bridge с прямым вызовом capture. Rust сохраняет ownership step lifecycle и durable metadata. Не вызывать TS SessionRunner. Изолированное хранилище snapshot Git objects должно переживать close, оставаться вне worktree и не менять исходные Git index/HEAD. Не менять глобальные пути bridge SDK ради snapshot. Старые history/event data читаются с отсутствующей optional metadata.

Tester owns `rust/e2e/tests/native-snapshot/`. Обязательны paired runtime в Git project, reopen, offline Rust build/fmt/test/clippy, bridge typecheck, canonical check и ревью. Exclusions, diff и restore имеют отдельные критерии последующих историй.
