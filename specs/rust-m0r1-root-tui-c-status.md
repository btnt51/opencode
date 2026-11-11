# M0.03.c — политика версий TUI/managed server принята

Runtime review ROOTC01–03 и финальное ревью акта/архива: CLEAR.
Профиль принят. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, briefs v1.0.2.
Это reference исходной v2, не Rust parity. Родитель M0.03 остаётся открытым.

| Случай | Наблюдаемое поведение |
| --- | --- |
| C01 | Source/local TUI с явным --server открывает настоящий Home, предупреждает о версии9.8.7 и сохраняет URL/PID/version сервера при открытом клиенте и после quit0 |
| C02 | Compiled dev9.8.8 без connection flags заменяет owned dev9.8.7; настоящий Home, тот же URL/password, новый PID/version9.8.8; quit0 сохраняет новый сервер |
| ROOTC03 | Public stop завершён0/empty stdout; status stopped; endpoint недоступен; обе исходные генерации наблюдены как отсутствующие |

Оба кадра120×30 содержат `Ask anything…`, `commands` и полный owned cwd.
C01 startup21.032с/shutdown0.305с; C02 startup9.180с/shutdown0.260с.
Нет timeout, fallback termination или сигналов. Смена PID проверена через
публичный /api/info; независимый непрерывный OS-наблюдатель связал PID с
start identity и owned cwd. Старая генерация отсутствовала через0.0602с после
публикации новой identity, новая — через0.0314с после публикации результата stop.
Оба окна меньше10с. После suite owned root удалён. Exit daemon не придуман.

## Проверки

- Один полный прогон: **7/7 unittest за256.611с**, включая A01–05 и B01/B02.
- Канонический `bun --no-env-file run check`: **35/35**,3.318с.
- Пять runtime preflights: PASS; Python AST, diff whitespace, coordinator audit PASS.
- Frozen test/brief/binary hashes совпадают; baseline tracked tree не изменён.
- [Qualification](rust-m0r1-root-tui-c-qualification.json) хранит итоговый gate отдельно от producer pending flags.

Источник/local использует точные конфиги и package-local dependencies из
[настроенного B runtime](rust-m0r1-root-tui-b-status.md). Compiled artifacts9.8.7/9.8.8
проверены по ранее принятой provenance, не пересобраны/перемещены; их прежняя
API-only квалификация сама по себе не принимала TUI. Текущий C02 имеет свой
реальный TUI кадр. Платформа Linux arm64/glibc; channel dev.

Первый coordinator preflight v1.0.1 остановился до запуска серверов: ожидалась
неверная форма --version. Наблюдено `opencode v9.8.7\n`, а не `9.8.7\n`.
Оба brief исправлены до v1.0.2, все пять preflights повторены успешно. Ошибка
ожидания сохранена в архиве, не объявлена ошибкой бинарника или успешным прогоном.

## Доказательства и повтор

[Архив](evidence/rust-m0r1-root-tui-c/public-observations.tar.gz) содержит35 members:
семь public case records, HTTP identities, operation/preflights, непрерывные
OS-witness snapshots, audit, unittest log и кадры. [Manifest](evidence/rust-m0r1-root-tui-c/manifest.json)
связывает SHA256 публичных members. [C01](evidence/rust-m0r1-root-tui-c/C01-frame.txt),
[C02](evidence/rust-m0r1-root-tui-c/C02-frame.txt) доступны отдельно.
Producer уже скрывает синтетический credential в public records; проверка
публичных bytes по фактическому значению пароля прошла. redactions.json пуст:
дополнительных замен при упаковке не потребовалось. Witness snapshot hashes
относятся к исходным локальным bytes; публичные hashes берутся из manifest.
Private raw streams остаются только в rust/target/qualification.

Повтор из continuation-worktree/rust/e2e:

```sh
python3 -B -m unittest discover -s tests/cli-root-tui -p 'test_*.py' -v
```

Задать ROOT_TUI_COMMAND_JSON, ROOT_TUI_SOURCE_RUNTIME_JSON,
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON, ROOT_TUI_DEV_A, ROOT_TUI_DEV_B,
ROOT_TUI_ARTIFACT_DIR и PYTHONPATH по operation/source-runtime в архиве.
Тесты не заменяют непрерывную внешнюю проверку генераций в10с окне.
Модели, ключи провайдеров и установленный managed service не использовались.

Source/local implicit cross-version runtime не квалифицирован; standalone,
explicit connection errors, session/continue/prompt и остальные root options
остаются открытыми. Следующий дочерний результат — M0.03.d, standalone lifecycle;
конечный профиль фиксируется обоими brief до исполнения.
