# Публичная приёмка 5-007, версия 1

Сначала представить план. Разрешён `rust/e2e/tests/native-shell/test_shell.py`. Использовать публичные Agent и provider с существующим сценарием записи наблюдений. Ниже три требования для одной проверки.

**STDIN01**. Локальный provider один раз вызывает `shell` в принадлежащем тесту каталоге с таймаутом 5000 мс. Команда состоит из четырёх строк LF, без завершающего LF.

```bash
set -o pipefail
python3 -c 'import sys; data=sys.stdin.buffer.read(); assert data == b"", repr(data); print("EOF")' &&
printf 'line-one\nline-two\n' |
python3 -c 'import sys; data=sys.stdin.buffer.read(); assert data == b"line-one\nline-two\n", repr(data); print("DATA=" + data.hex())'
```

Точный stdout с завершающим LF.

```text
EOF
DATA=6c696e652d6f6e650a6c696e652d74776f0a
```

stderr пустой, exit 0, signal null, timedOut/cancelled/truncated false.

**STDIN02**. События вывода, tool result, история и второй запрос модели сохраняют содержимое и call ID. Два запроса и финальный `CASE_DONE`.

**STDIN03**. Снимки fixture до и после совпадают. Сохранить фактическое наблюдение до смысловых assertions, при исходном сбое сохранить первичную ошибку и отдельные ошибки capture/persist. Всегда выполнить cleanup. Публичный close возвращает `result:null`, агент завершается с exit 0 за десять секунд, provider/pipes/readers закрываются.

Тестер выполняет AST-проверку. Координатор запускает новый unittest с заданными путями бинарника, Bun, host и каталога артефактов. В запуске используется fresh DB и shell-enabled профиль.
