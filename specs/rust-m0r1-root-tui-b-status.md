# M0.03.b — managed TUI reference принят в настроенном dev-runtime

Все требуемые наблюдения получены; итоговое ревью CLEAR. Принят профиль закреплённой v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`
по briefs v1.1.1. CLI/TUI/server исходные, без изменения baseline.
Это source/local development runtime с объявленной конфигурацией; переносимость
чистого cwd без dev-конфигов этим актом не принимается. Родитель M0.03 открыт.

| Случай | Фактическое наблюдение |
| --- | --- |
| B01 | Root без connection flags стартует отсутствующий owned managed service; реальный Home; quit0 оставляет сервер доступным |
| B02 | Второй root использует тот же URL/PID/version local; без startup/restart announcement; quit0 сохраняет сервер |
| ROOTB03 | Public stop0/empty stdout; status stopped; endpoint недоступен; ранее наблюдённая генерация PID отсутствует |

Обе TUI-фазы показали в одном VT-кадре120×30 composer `Ask anything…`, `commands`
и полный cwd. Клиенты завершились0 без сигналов, timeout или fallback. Четыре
HTTP /api/info наблюдения (open/after quit ×2) подтвердили одну идентичность.
Координатор отдельно зафиксировал живую owned генерацию с start identity, затем
её отсутствие через **0.046с** после опубликованного результата stop (в пределах10с), затем удаление Q. Snapshot результата команды, filemtime и время OS-наблюдения сохранены. Exit code daemon не придуман: наблюдён
exit0 public stop CLI, а OS-проверка подтверждает отсутствие daemon.
Producer-флаги pending/final_accepted:false сохранены; внешняя приёмка отдельно
в [qualification](rust-m0r1-root-tui-b-qualification.json).

## Проверки и границы результата

- Настроенный B-профиль: **1/1 unittest**, две ordered TUI-фазы, **102.802с**.
- A01–05: **пять сохранённых passes** из r2; тот общий запуск завершился FAIL на подготовке B. Test source идентичен новому B-запуску, A inputs не менялись. Это не один успешный прогон6/6.
- Runtime preflight без явного preload: service status0/stopped/empty stderr, **5.429с**.
- Канонический Bun check35/35; Python AST и root observation audit PASS; source/runtime-boundary review CLEAR.

Использованы точные pinned bytes packages/cli/bunfig.toml и tsconfig.json;
Q/cwd/node_modules ссылается на **baseline/packages/cli/node_modules**, сохраняя
package-local aliases/store links. Хэши конфигов и link identity неизменны до/после.
Данные frozen public inputs находятся в [fixture manifest](fixtures/rust-m0r1-root-tui-b/manifest.json).

Два неуспешных запуска сохранены:
1. r1: A5 PASS, B FAIL до Home (159.805с). Без cwd dev-конфигурации дочерний source-runtime не запустился. [B00](fixtures/rust-m0r1-root-tui-b/clean-runtime-failure.json) остаётся наблюдённым ограничением и не превращён в положительный pass.
2. r2: A5 PASS, B setup FAIL (120.932с): coordinator передал корневой dependency root вместо package-local alias root. Даже cleanup CLI вернул1 из-за отсутствующего preload; это не переименовано в успешный stop. Внешняя проверка подтвердила отсутствие baseline managed processes и fixture-prefix directories перед retry.

[Публичный архив](evidence/rust-m0r1-root-tui-b/public-observations.tar.gz) содержит
39 members: positive observations/HTTP/frames, operation/preflight, OS identity
checks, root audit, frozen inputs, reused A observations и hashes failed attempts.
Private raw stdout/stderr сохранены локально под rust/target/qualification;
в публичный архив не включены. [B01 frame](evidence/rust-m0r1-root-tui-b/B01-frame.txt)
и [B02 frame](evidence/rust-m0r1-root-tui-b/B02-frame.txt) доступны отдельно.

## Повтор

Из continuation-worktree/rust/e2e задаются ROOT_TUI_COMMAND_JSON,
ROOT_TUI_ARTIFACT_DIR и ROOT_TUI_SOURCE_RUNTIME_JSON по operation/source-runtime
в архиве. Зависимости pyte доступны через rust/target/tui-python-deps.
Полный локальный набор:

```sh
python3 -B -m unittest discover -s tests/cli-root-tui -p 'test_*.py' -v
```

Для focused B требуется также добавить tests/cli-root-tui в PYTHONPATH:

```sh
python3 -B -m unittest test_root_tui.RootTUITests.test_b01_b02_managed_service_and_public_stop -v
```

Перед TUI выполняется описанный в brief preflight без явного preload. Внешняя
проверка генерации остаётся обязанностью координатора, не заменяется unit verdict.
Модели/реальные credentials/установленный сервис не использовались. Full CLI/M0,
compiled/version replacement, standalone и session/prompt profiles открыты.
Следующий результат — M0.03.c: политика несовпадения версии managed-сервера;
точный runtime-профиль и ожидаемые исходы фиксируются brief до исполнения.

R3 также сохранён: публичный B-тест прошёл1/1 за93.309с, но внешнее after-наблюдение было поздним и не подтверждало10с окно. Это не принятый полный результат. R4 повторил тот же код/inputs с непрерывным внешним наблюдением; окно подтверждено. Archive pending-флаги отражают момент записи; финальная приёмка оформлена отдельным qualification после CLEAR.
