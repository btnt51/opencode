# M4.01.a — native read текста и каталогов

**M4.01.a принят; финальное ревью CLEAR.**
FILE01–06, briefs v1.0.3. Rust-continuation предоставляет один инструмент `read`
с `--step-accounting logical --tool-policy read`. Он читает файлы и каталоги
нативно, сохраняет tool result в истории и передаёт модели текст результата.
Остальные tool policies и существующий текстовый TUI сохранены.

## Rust → оригинальный OpenCode

| Проверка | Результат |
| --- | --- |
| Unicode, CRLF, некорректный UTF-8, пустой файл | Совпадает model-facing content |
| Offset/limit, 2000 строк, 50 KiB страницы, длинная строка | Совпадают страницы и continuation markers |
| Каталог и symlink, относительный/абсолютный путь, внешний owned файл | Совпадают результаты на тех же файлах |
| Missing, binary, offset out of range, FIFO | Совпадают результаты ошибок; FIFO не блокирует агент |
| Отрицательный offset | Оба отвергают аргумент; native возвращает короткую sanitized ошибку, оригинал — подробную validation diagnostic |
| Лишнее поле аргументов | Найденное расхождение исправлено: как оригинал, Rust игнорирует поле; schema по-прежнему additionalProperties:false |
| PNG | Явный UNSUPPORTED_MEDIA: вложения остаются открытой частью родителя |
| Policy none | Read не объявляется/не исполняется, данные не попадают в модель; новый текстовый запрос работает |

Финальный native corpus: **22 случая,1/1 unittest,246.419s**,65 запросов
только к локальному провайдеру. В каждом случае новый запрос в том же процессе
проверяет продолжение; файлы, типы и symlink targets не изменены. Public close
успешен у22 агентов, readers/pipes закрыты, временные DB удалены. OS-наблюдение:
45 наблюдавшихся поколений процессов больше не выполняются.

Оригинал: **20/20** через зарегистрированный `read` в настоящем Session runner,
ROOTH tools-enabled fixture и закреплённый commit
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Это не сравнение с сырым filesystem API.
18 неизменённых вызовов переиспользованы из v102-r2 после проверки одинаковых
literal arguments, пути проекта и fixture snapshots. Изменённый unknown-argument
и новый случай missing с уникальным именем повторены на оригинале в v103-r3.
Подстановки путей и нормализация результата не используются. Source helpers
очищены, health identity каждого сервера сохранена.

Проверки финального Rust: build/fmt/clippy(-D warnings), **36 Cargo tests**.
Затронутые регрессии: **6 bash-сценариев** и **6 echo/cancel/coordinator tests**
прошли на read-enabled runtime; общие agent/logical модули после этого не менялись.
После последнего изменения только read argument validation повторён весь native
read corpus. Canonical **Bun35/35** прошёл; TypeScript/Protocol/HttpApi не менялись.
[Краткий отчёт с hashes](rust-native-read-qualification.json).
Полные runtime/provider/history/filesystem/process captures остаются приватно в
rust/target/qualification/native-read-v103-r3 и предыдущих попытках v102-r1/r2.

Ранний r1 остановился по READY10s, а ошибка диагностического finally скрыла часть
исхода; сбор evidence исправлен. R2 прошёл native corpus и выявил через оригинал
excess-property mismatch. Ревью дополнительно нашло cleanup при неудачном Popen;
владелец тестов исправил его. Эти исходы не переписаны успешными результатами.

## Открытые границы

Это opt-in trusted-host read-only режим, включая явно разрешённые внешние пути,
без sandbox или новой root whitelist. Страницы ограничивают вывод; regular file
пока загружается целиком, общий allocation/resource policy остаётся M4.12.
Изображения/PDF attachments, альтернативные имена, инструкции при чтении,
полный MIME/filesystem/encoding/platform corpus — M4.01.b–e. Поэтому M4.01 остаётся
частичным. Интеграция coding tools в существующий TUI остаётся отдельным результатом.

Следующая поставка — M4.02: native glob/text search, затем M4.03 edit/write.
