# Публичное задание v1.0, 6-001 / M5.01.r01.local-overlays

Сначала вернуть план проверок и дождаться сигнала. Затем писать собственные тесты только в rust/target/seq-refactor-worktree/rust/e2e/tests/provider-config/. Python stdlib HTTP, subprocess, unittest. Не читать и не искать исходники продукта, не исследовать внутреннее устройство. Синтетические данные и временные рабочие каталоги, без реальных секретов, внешней сети и вызовов модели. Результат частичный для 6-001.

Запускать OPENCODE_RUST_BIN с аргументами `serve --db ABS --directory ABS --base-url LOOPBACK_URL --model fixture --bun ABS --host ABS --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on`. Bun и host из OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Передать OPENCODE_RUST_HTTP_TOKEN (синтетический ASCII-токен 32–128 букв/цифр). Дождаться строки JSON с event=ready и url. GET с Authorization: Bearer TOKEN. Ограничить ожидания, завершить процесс и убрать временные файлы.

- **C01.** Приоритет по возрастанию от OPENCODE_CONFIG_DIR через явный файл OPENCODE_CONFIG, прямые файлы предков и проекта, каталоги .opencode предков и проекта до OPENCODE_CONFIG_CONTENT. Предок раньше потомка, opencode.json раньше opencode.jsonc. Допустимы комментарии и завершающие запятые JSONC. Документ с синтаксической ошибкой пропускается.
- **C02.** GET /api/config возвращает 200 и массив отдельных документов type=document с info и абсолютным path в порядке приоритета. У inline path отсутствует. Запись type=directory с абсолютным path следует за документами глобального и каждого существующего .opencode.
- **C03.** GET /api/provider и /api/provider/fixture возвращают 200, {location:OBJECT,data:ARRAY} и {location:OBJECT,data:OBJECT}. Для providers.fixture поздние значения определяют непустое name и package, settings и body рекурсивно объединяют объекты, массивы, скаляры и null заменяются. Заголовки сравниваются без учёта регистра. Поздний слой определяет написание и значение. activation=enabled.
- **C04.** GET /api/model возвращает 200, {location:OBJECT,data:ARRAY}. Модель наследует settings, body, headers провайдера до собственных переопределений. Использовать свободные ключи settings. Для новой модели id=modelID, providerID=fixture, name=id, enabled=true, status=active, variants=[], time={released:0}, cost=[], limit={context:200000,output:32000}, capabilities={tools:true,input:["text","image"],output:["text"]}. Явные name, modelID, limit переопределяют defaults.
- **C05.** Без location в запросе используется --directory. Проверить неизменность файлов.

Пример. Ранний settings={nested:{a:1,b:1},items:[1]}, headers={"X-Mode":"early"}, затем settings={nested:{b:2},items:[2]}, headers={"x-mode":"late"}. Результат {nested:{a:1,b:2},items:[2]} и только x-mode:late. Модель с nested.b=3 получает {nested:{a:1,b:3},items:[2]}. Включить {}, false, 0, null и два провайдера.

Из продуктового rust/ координатор запускает `python3 -m unittest discover -s e2e/tests/provider-config -v`. Отчёт только о публичных результатах.

## Уточнение v1.0 к C01–C05

Аргумент --db задаёт абсолютный путь к файлу SQLite в существующем временном каталоге. В профиле serve указывать --tool-policy none --timeout-ms 15000 --max-steps 1.

Ранний документ
```json
{"providers":{"fixture":{"name":"Fixture","package":"@opencode/ai/providers/openai/responses","settings":{"nested":{"a":1,"b":1},"items":[1]},"headers":{"X-Mode":"early"},"body":{"nested":{"a":1,"b":1}},"models":{"alias":{"modelID":"wire-model","limit":{"context":4096}}}}}}
```

Поздний документ
```json
{"providers":{"fixture":{"settings":{"nested":{"b":2},"items":[2]},"headers":{"x-mode":"late"},"body":{"nested":{"b":2}},"models":{"alias":{"settings":{"nested":{"b":3}},"body":{"nested":{"b":3}}}}}}}
```

Пример порядка при одном документе каждого источника. Глобальный document → глобальный directory → explicit document → прямые документы предка и проекта → document предка в .opencode → его directory → document проекта в .opencode → его directory → inline document без path. Для каждого файла проверить собственные path и info. Неверный документ должен иметь обнаруживаемое имя, например opencode.jsonc.

В ответах поля package, settings, body, headers лежат непосредственно на провайдере и модели. У fixture в settings и body nested={a:1,b:2}, у модели nested={a:1,b:3}. Оба наследуют items=[2], headers={"x-mode":"late"} и package. В модели id="alias", modelID="wire-model", name="alias", limit={context:4096,output:32000} без input. Переопределения модели не меняют провайдера. Дополнительные записи каталога разрешены. Повторные GET стабильны. Сохранить байты всех файлов конфигурации до запуска и сравнить после запросов и завершения. Временная база может измениться.

## Пример приоритета C01–C05

При рекурсивном объединении {"old":true} и {} остаётся {"old":true}. Поздний пустой массив полностью заменяет ранний массив.

Вместо произвольного ключа marker у каждого документа использовать валидные providers.fixture.name="Source-N", package и models.alias.headers={"X-Source":"N","X-Only-N":"N"}. Чередовать package @opencode/ai/providers/openai/chat и @opencode/ai/providers/openai/responses. Остальные поля исходного примера сохраняются. У каждого документа свои name, package и headers. В итоговом провайдере и модели побеждает последний применимый источник, все независимые X-Only-N сохраняются. Проверить порядок по префиксам цепочки от глобального до inline, задавая документы до запуска. В ответах provider и model location.directory совпадает с абсолютным --directory.
