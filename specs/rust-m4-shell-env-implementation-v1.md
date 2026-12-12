# Задание на реализацию 5-006, версия 1

Проверить `M4.05.r02` на Rust `104b96996da9c0e5a73c2b0bb17f1e0212f8e665` и Original 2.3.2 `0cb1d0f04eade50562487292f53f5146cb07734d`. Публичный контракт и точная тестовая команда в [задании тестеру](rust-m4-shell-env-tester-v1.md). Production ownership при подтверждённом дефекте наследования ограничено `rust/cli/src/agent/shell.rs`.

- **ENV01**. В изолированном процессе начальные значения `SYNTHETIC_OVERRIDE=parent-value`, `SYNTHETIC_UNSET=parent-present`. Команда показывает, что дочерний `/bin/sh` с `env -u` получает override и unset. Bash сохраняет прежние значения до и после вызова потомка. Читаются только два синтетических ключа.
- **ENV02**. Public event/history/provider сохраняют одинаковый tool result и call ID. Два запроса модели, `CASE_DONE`, fixture unchanged.
- **ENV03**. Capture до assertions, проверяемое закрытие и failure-safe evidence, как в принятом сценарии `cwd`.

Original 2.3.2 Shell.create наследует локальное окружение и принимает публичные `command/cwd/timeout`. M4.05.a/b подтвердил наследование одного ключа; override/unset в этой командной форме проверяются новым точечным Original вызовом. Для этого результата импортируются пять циклов M4.05.a/b. Политика пересылки credentials и редактирования output в M4.11 остаётся отдельной.

Переиспользовать CWD test runtime, проверить ENV01–03, канонический check и независимое ревью. При правке Rust выполнить fmt/build/test/clippy.
