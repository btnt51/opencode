# M4.02 — native glob/grep

**M4.02 принят; финальное ревью CLEAR.**
SEARCH01–06, briefs v1.0.2. В существующий Rust-агент добавлен logical-only профиль
`--tool-policy search --search-binary /absolute/path/to/rg`, предоставляющий glob и grep.
Rust запускает закреплённый ripgrep непосредственно с массивом аргументов, без shell
и TypeScript-исполнителя. Предыдущие tool policies сохраняются.

## Проверено сначала на Rust, затем на оригинале

19 native invocations, **2/2 unittest**, 42.178s, два переиспользуемых
агента и свежие сессии. 17 поисковых вызовов сравнены с настоящими зарегистрированными
glob/grep оригинального OpenCode, commit3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Два оставшихся случая проверяют native none-policy: инструменты не объявляются,
не исполняются и не передают результаты модели; следующий текстовый запрос работает.

| Группа | Проверенное поведение |
| --- | --- |
| Glob | Обычные/скрытые файлы, исключение.git, пустой результат, defaultlimit100 из105 допустимых файлов и notice |
| Grep | Regex/literal/case options, скрытые файлы, .gitignore и include override, пустой результат |
| Unicode и строки | UTF8 byte offsets/submatches, исходные LF, single-file line order, точные страницы100/1, preview2000characters и... |
| Аргумент как данные | Literal --help остаётся шаблоном, shell не используется |
| Ошибки | Missing path, non-directory glob root, invalid regex/limit; структурированные recoverable native errors, NEXT_DONE после каждой в том же процессе/сессии |
| История | Correlated tool result и SEARCH_DONE; metadata/output/isError не передаются провайдеру |

Оригинал не задаёт сортировку между файлами. Фактический порядок сохранён в captures;
полные результаты сравниваются как полные множества строк, включая путь/номер/текст.
Formatter проверяется точно в наблюдаемом порядке. Для ограниченного glob проверены
100 уникальных результатов из105 допустимых и точный notice; для single-file grep
точный prefix. Это не заявление о лексикографической сортировке. Byte offsets и
submatches native дополнительно проверены независимо по fixture bytes.

В обоих runtime используется один rg ripgrep 15.2.0 (rev e89fff89ac) с записанным hash:
Native получает абсолютный executable, original находит его первым в контролируемом
PATH. Скачиваний и внешних моделей нет. Provider fixture локальный, все ключи
синтетические. Оригинальные диагностические тексты ошибок могут отличаться от
коротких native сообщений: сравнивается соответствующий класс отказа.

Файлы/типы/hash/symlink targets fixture, включая.git probe, не изменены после
Rust и оригинального сравнения. Source helpers очищены; identity source server
сохранилась. Public close обоих native агентов успешен, readers/pipe handles закрыты;
все наблюдавшиеся принадлежащие прогону процессы завершились.

Проверки: **36 Cargo tests**, build/fmt/clippy(-D warnings), canonical **Bun35/35**;
**3 read регрессии** (file/page/error плюс продолжение), **6 bash сценариев**, **6
echo/cancel/coordinator tests** на том же бинарнике/общем runtime.
[Краткий отчёт с hashes/исходами](rust-native-search-qualification.json).
Полные provider/history/процессные/файловые captures приватны в
rust/target/qualification/native-search-v102-r4; original comparison и затронутые
регрессии — native-search-v102-r2, read smoke — native-search-v102-r1.

## Границы

Это trusted-host read-only поиск, не filesystem sandbox. Профили search/read/shell
пока включаются отдельно; их совместная доступность в coding/TUI пути остаётся
отдельным результатом. Native rg deadline/cancel/reap реализованы; forced timeout
и cancellation поискового процесса не входили в этот конечный paired corpus.
Не-UTF8/необычные имена, hostile filesystem races и общие resource/platform gates
остаются в M4.08/.12/M8. Приёмка M4.02 относится к исходному критерию фиксированного
проекта: glob/text search, порядок в объявленных границах, exclusions и truncation.

Начальная попытка остановилась в подготовке expected none-policy records до запуска
агента. Исправления затронули тестовый стенд. После успешного corpus ревью потребовало
независимую очистку и сохранение partial evidence на ошибочных путях; analyst
подтвердил прежний контракт без новых сценариев. Фактические ранние исходы сохранены.

Следующий результат — M4.03: native edit/write и те же операции на оригинале.
