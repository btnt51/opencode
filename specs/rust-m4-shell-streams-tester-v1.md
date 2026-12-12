# Публичная приёмка 5-008, версия 1

Сначала представить план. Разрешён `rust/e2e/tests/native-shell/test_shell.py`. Переиспользовать публичный Agent, локальный provider и принятую операцию запуска и записи наблюдений. Тест использует fresh DB, shell-enabled профиль и свой рабочий каталог. Ниже три требования для одной проверки.

**PIPE01**. Provider вызывает `shell` один раз с буквальной командой и таймаутом 5000 мс.

```bash
printf 'PIPE_OUT\n' && printf 'PIPE_ERR\n' >&2
```

Точный результат.

```json
{"stdout":"PIPE_OUT\n","stderr":"PIPE_ERR\n","exit":0,"signal":null,"timedOut":false,"cancelled":false,"truncated":false}
```

Соединённые stdout events дают `PIPE_OUT\n`, stderr events дают `PIPE_ERR\n`. Проверить session/item/call ID. Порядок событий между потоками может различаться.

**PIPE02**. Распарсить completed content и сравнить со всем ожидаемым объектом. История и следующий provider request сохраняют ту же строку content и тот же call ID. Два requests и `CASE_DONE`.

Координатор проверяет merged output в Original как мультимножество строк. Два значения ниже представляют ровно по одной строке с LF, всего 18 байт.

```text
PIPE_OUT
PIPE_ERR
```

**PIPE03**. Снимки fixture до и после совпадают. Сохранить фактическое наблюдение до смысловых assertions, при исходном сбое сохранить первичную ошибку и отдельные ошибки capture/persist. Всегда выполнить cleanup. Публичный close возвращает `result:null`, агент завершается с exit 0 за десять секунд, provider/pipes/readers закрываются.

Добавить пустой `expected_stderr` по умолчанию в принятую операцию успешного вызова и сохранить проверки CWD, ENV и STDIN. Тестер выполняет AST-проверку. Координатор запускает тесты с заданными путями бинарника, Bun, host и каталога артефактов.
