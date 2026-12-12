# Публичная приёмка 5-010, версия 1

Сначала представить план. Разрешён `rust/e2e/tests/native-shell/test_shell.py`. Запустить настоящий процесс `agent` с действующим shell-enabled профилем, тестовым проектом, fresh DB и loopback provider. Переиспользовать принятое чтение публичных событий, запись наблюдений и cleanup. Координатор предоставляет пути Rust, Bun, host и evidence.

**STREAM01**. `ROOT_SHELL_RELEASE_MARKER` задаёт абсолютный принадлежащий тесту путь вне project fixture. Он соответствует каталогу артефактов и сначала отсутствует. Provider вызывает `shell` один раз. Подставить shell-quoted абсолютный путь вместо `'ABS_RELEASE_MARKER'`. Между тремя строками LF, завершающего LF нет. Таймаут 5000 мс.

```bash
printf 'FIRST\n' &&
while [ ! -f 'ABS_RELEASE_MARKER' ]; do sleep 0.02; done &&
printf 'LAST\n'
```

Сохранить stdout event с `FIRST\n`, пока начатый `shell` жив и не zombie. Завершение и `LAST` ещё отсутствуют. Создать marker после сохранения этого наблюдения.

**STREAM02**. Итоговый stdout `FIRST\nLAST\n`, stderr пустой, exit 0, signal null, timedOut/cancelled/truncated false. События двух потоков составляют тот же результат. История и свежий provider continuation сохраняют строку content и call ID. Два requests и финальный `CASE_DONE`.

Координатор проверяет ту же команду в Original. До release нужны status running и output `FIRST\n`, после release — status exited, exit 0 и `FIRST\nLAST\n`.

**STREAM03**. Зафиксировать порядок раннего наблюдения, release и завершения. Снимки fixture до и после совпадают. Сохранять фактические наблюдения, первичную ошибку и отдельные сбои capture/persist. Всегда очистить marker и закрыть ресурсы. Close возвращает `result:null`, агент завершается с exit 0 за десять секунд, provider/pipes/readers закрываются. При сбое release завершить принадлежащую тесту команду через публичные операции.

Тестер выполняет AST-проверку. Координатор выполняет runtime.
