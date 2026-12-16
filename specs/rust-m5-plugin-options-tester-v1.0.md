# Публичная проверка 6-027 v1.0

Сначала отправить план. Писать только в rust/e2e/tests/plugin-options/. Использовать публичные CLI, HTTP, маркеры и stderr, без поиска исходников и других материалов реализации.

Доступны абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_OPTIONS_OUTPUT с public.json SHA-256 f3e974577d998a8cdafec75c68905b47c96558add43f39940aa61717a0b35e2a, OPENCODE_TEST_LOCAL_FIXTURE_ROOT=/sandbox/fixtures с неизменяемым j. Хеши плагина взять из public.fixture. Входы и ожидания брать из public.profiles, не выводить их из ответов кандидата.

Из продуктового rust/e2e координатор выполнит `python3 -m unittest discover -s tests/plugin-options -p 'test_*.py' -v` и отдельно проверки 6-008–010. Этот набор не требует новой формы bridge.open.plugins.

## Публичный контракт 6-027 / M5.08.r05 v1.0

**O01.** Для каждого из восьми профилей omitted, empty, valid, null, array, boolean, number, string создать свежие HOME, XDG, TMPDIR, БД и workspace. Записать public.profiles[NAME].input в отдельный абсолютный CONFIG_FILE вне автоматически обнаруживаемых путей. Задать OPENCODE_CONFIG=CONFIG_FILE.

```text
BIN serve --db ABS_DB --directory ABS_WORKSPACE --base-url http://127.0.0.1:49377/v1 --model fixture-unused --bun BUN --host HOST --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode promise --plugin /sandbox/fixtures/j
```

/sandbox/fixtures только для чтения, собственный /sandbox/markers, без внешней сети, личных данных и credentials. Не создавать сессию и не обращаться к модели. Задать синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв или цифр. Готовность {event:"ready",url:URL} за 70 с. Для /api/* использовать Basic base64(opencode:TOKEN). Клиенту отводится общее окно опроса 10 с после ready, обработчики не ждут регистрации.

**O02.** GET /api/config возвращает массив entries. Найти ровно один document с path равным CONFIG_FILE. Сравнить его info целиком с public.profiles[NAME].document. Для пяти неверных значений ожидается plugins=[] и commands.preserved.template равное KEEP. Значения null, [], false, 0, "invalid" не превращать в {}.

**O03.** GET /api/plugin возвращает {location,data:[…]}, location.directory равен ABS_WORKSPACE. Все записи с id=fixture.javascript или source.path=/sandbox/fixtures/j должны в точности совпадать с public.profiles[NAME].plugins. У корректного профиля ровно одна активная запись с source local, указанным path и features.server=true. При неверных options таких записей нет. Прочие записи разрешены.

У корректных профилей /sandbox/markers/j.json равен public.profiles[NAME].marker. При omitted/empty передаётся {}, при valid сохраняются все значения и типы, включая false, 0, null и вложенный массив. У неверных профилей метка отсутствует до запуска, во время работы и после штатного закрытия.

**O04.** Для каждого неверного профиля stderr содержит предупреждение со следующими полями

```json
{"level":"WARN","path":"$.plugins.0","kind":"invalid","action":"skipped malformed recognized value"}
```

Допустимы source и timestamp, формат строки не фиксируется. Сервер продолжает работать.

- Тот же CLI target и явный CONFIG_FILE с {"commands":{"preserved":{"template":"KEEP"}}} дают прежние options {}, реальную активную регистрацию и метку.
- Профиль valid без обоих аргументов --plugin-mode и --plugin показывает документ, но не активирует плагин и не создаёт метку. Документ сам по себе не расширяет разрешённые источники исполнения.

Транспортный INVALID_REQUEST не заменяет эти результаты.

**O05.** Различать JSON boolean и number, отсутствующее поле и null. Порядок массивов значим. Байты плагина и CONFIG_FILE неизменны. POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"} должен дать {"id":"close","ok":true,"result":null}, выход 0 и завершение принадлежащих приложению процессов за 10 с. При активации до close зафиксировать реальные обычные каталоги TMPDIR/opencode-rust-bridge-* и проверить исчезновение до уборки sandbox. Прочие файлы TMPDIR не считать профилями.

Область — server Promise options выбранного источника. GUI/TUI, собственные схемы сторонних плагинов, reload, приоритет нескольких одинаковых записей и отказы источников вне проверки.
