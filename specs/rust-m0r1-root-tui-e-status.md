# M0.03.e — явные ошибки подключения приняты

ROOTE01–04, briefs v1.0.1. Runtime gate и финальное read-only ревью CLEAR;
профиль принят. Pinned v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`;
source/local development runtime, Linux arm64/glibc. Это reference исходной
версии; Rust parity и родитель M0.03 остаются открытыми.

| Случай | Фактический результат |
| --- | --- |
| E01 | --server U без обеих password env: exit1/empty stdout; Server at U did not provide a compatible V2 health response |
| E02 | --server U с неверным synthetic primary password, legacy отсутствует: тот же exit1/diagnostic; сервер сохранён |
| E03 | --server V, owned bound-but-not-listening port: exit1/empty stdout; Could not reach server at V |

Сигналов, timeout/fallback и TUI-рендера не было. Перед/после E01/E02 независимые
правильно авторизованные /api/info пробы получили200 с прежними PID/version local/URL.
Отдельные пробы без/с неверным паролем получили401 с пустым body. Это HTTP-наблюдения
самостоятельных запросов, **не** трасса CLI, его headers или request count.
Именно пустой401 приводит CLI к generic health diagnostic; friendly password
message не выдумано. E03 отдельная socket-проба дала ECONNREFUSED111; HTTP-статус/body
не заявлены. Порт оставался зарезервирован на протяжении вызова.

## Проверки и cleanup

- Полный обязательный gate: **5/5 за128.083с** — новые E01–03 и A04/A05.
- Остальные A/B/C/D не перезапускались: неизменность их методов/helpers/runtime
  проверена по AST и финальному diff. Из старых методов изменён только tearDown
  изолированной E-веткой учёта observations; её влияние проверено ревью.
- Канонический `bun --no-env-file run check`: **35/35 за3.368с**; AST/diff PASS.
- В каждом E public managed status после случая: stopped+LF, exit0/empty stderr.
- Два настоящих foreground serve --stdio процесса завершились естественно после
  stdin EOF, exit0/no signal в пределах10с. Непрерывный внешний observer связал
  живые поколения с PID/start identity и зафиксировал nonrunning; финальный audit
  подтвердил отсутствие этих PID и удаление всех трёх owned roots.
- Frozen source/brief hashes, pinned baseline/cleanliness и exact runtime config/link
  подтверждены. Static и финальное runtime/archive ревью CLEAR.

[Qualification](rust-m0r1-root-tui-e-qualification.json) хранит финальную приёмку
отдельно от frozen audit/reuse pending flags. [Архив](evidence/rust-m0r1-root-tui-e/public-observations.tar.gz)
содержит30 members; [manifest](evidence/rust-m0r1-root-tui-e/manifest.json) связывает
SHA256 public records, HTTP bodies/readiness, operation/reuse, OS witnesses,
coordinator scripts/audit и unittest log. Полные redacted stderr клиентов остаются
локально под rust/target/qualification; в архиве только логические summaries и
хэши private streams. Synthetic plaintext/Basic-token patterns проверены на отсутствие.
Реальные ключи провайдеров, модели, установленный managed service и proxy не использовались.

## Повтор

Из continuation-worktree/rust/e2e с разрешённым localhost задать
ROOT_TUI_COMMAND_JSON, ROOT_TUI_SOURCE_RUNTIME_JSON,
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON, ROOT_TUI_ARTIFACT_DIR по operation в архиве.
PYTHONPATH включает rust/target/tui-python-deps и tests/cli-root-tui.

```sh
python3 -B -m unittest \
  test_root_tui.RootTUITests.test_e01_missing_password_rejected_by_real_server \
  test_root_tui.RootTUITests.test_e02_wrong_password_rejected_by_real_server \
  test_root_tui.RootTUITests.test_e03_refused_endpoint_fails_cleanly \
  test_root_tui.RootTUITests.test_a04_missing_directory_fails_before_server_request_or_tui \
  test_root_tui.RootTUITests.test_a05_server_and_standalone_conflict_fails_early -v
```

Установить exact supplied CLI bunfig/tsconfig и B/packages/cli/node_modules alias
до status-without-explicit-preload/version preflights. Оба должны вернуть0/empty stderr,
соответственно stopped+LF и opencode vlocal+LF. Клиенты ограничены90с, EOF shutdown10с;
fallback не является приёмкой. Observer запускается до тестов; scripts находятся в архиве.

Другие error/runtime profiles и root options остаются открытыми. Следующий результат —
M0.03.f: открытие существующей сессии. Конечные случаи фиксируются обоими brief до исполнения.
