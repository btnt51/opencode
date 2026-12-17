# Публичный контракт M5.08.r06 v1.0 для 6-047

Писать только rust/e2e/tests/plugin-source-failure/. Сначала подготовить план. Использовать публичные CLI и HTTP, собственные слушатели, входные файлы и метки.

**SF01. Доверенные входы**

Проверить SHA-256 OPENCODE_TEST_SOURCE_INPUTS `c702d6ec098143e2a2f8947cdb3dfad8d3f7f4f91226a5d92e3fc5d4ca44c596` и OPENCODE_TEST_SOURCE_OUTPUT `27f33764b5b76b8aa77182ae609583e6648731b40cfc89e3bd13e5fe2984c546`. Сверить inputs.files относительно /sandbox и неизменённые входы реестра 6-026 в OPENCODE_TEST_DEPENDENCY_REGISTRY. Доступны /sandbox/fixtures, /sandbox/broken, /sandbox/git/plugin.git, собственный /sandbox/markers, абсолютные BIN, BUN и HOST в OPENCODE_RUST_BIN, OPENCODE_BUN и OPENCODE_BRIDGE_HOST. Не изменять входы и не устанавливать пакеты заранее.

**SF02. Четыре холодных запуска**

Для каждого NAME создать отдельные HOME, XDG, TMPDIR, DB и ROOT. Каталог меток изначально пуст. Записать public.profiles[NAME].config во внешний CONFIG_FILE, задать OPENCODE_CONFIG. TARGET взять из inputs.targets.

```text
BIN serve --db DB --directory ROOT --base-url http://127.0.0.1:49378/v1 --model fixture-unused --bun BUN --host HOST --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on --plugin-mode promise --plugin /sandbox/fixtures/j --plugin TARGET
```

Синтетический OPENCODE_RUST_HTTP_TOKEN из 32–128 букв или цифр. Ожидать {event:"ready",url:URL} до 70 с. Для /api/* использовать Basic opencode:TOKEN без Origin. Не создавать Session и не обращаться к модели.

Задать npm_config_registry=http://127.0.0.1:49376/. В registry реестр отвечает 404 для отсутствующего пакета. В dependency он отдаёт исходные маршруты 6-026, кроме inputs.leaf с ответом 404. Git на 127.0.0.1:49377 обслуживает только предоставленный репозиторий на чтение. В local обращений к ним нет.

**SF03. Инвентарь и активация**

Опросить GET /api/plugin до терминальных состояний в общем окне 60 с. Отдельный HTTP-запрос занимает до 10 с. Первые списки могут быть неполными. Выбрать записи по source J и TARGET. Порядок и все поля совпадают с profile.plugins, кроме <ref>, соответствующего ^err_[0-9a-f]{8}$. У failed поле id отсутствует. Повторный GET сохраняет обе записи и ref. Прочие штатные записи допустимы.

В /sandbox/markers есть только j.json, полностью равный profile.markers["j.json"]. Тест не создаёт этот файл. Сервис остаётся жив. Не запускаются запасные server.js и index.js, Git HEAD и недоустановленный пакет.

**SF04. Трафик**

Сопоставить мультимножество {method,port,path,status,authorization} с profile.traffic с учётом повторений в любом порядке. Не должно быть других обращений к пакетам, архивам и Git, авторизации, внешних обращений или запросов к слушателю модели. Проверить неизменность входных файлов до и после.

**SF05. Завершение**

До закрытия зафиксировать реальные обычные каталоги TMPDIR/opencode-rust-bridge-*. Отправить POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}. В общем окне 10 с ожидать ok:true, result:null, exit 0, EOF и исчезновение профилей до собственной уборки. До выхода единственная метка j.json. Слушатели останавливать после продукта. Полный аудит потомков выполняет координатор.

Из rust/e2e выполнить `python3 -m unittest discover -s tests/plugin-source-failure -p 'test_*.py' -v`.
