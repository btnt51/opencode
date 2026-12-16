# Исполнителю 6-010 v1.1

Сейчас выполнить только этот атом в общем продуктовом дереве rust/target/seq-refactor-worktree ветки epic-six. Сохранить изменения других авторов. Допустимы только необходимые изменения rust/bridge-host/ и rust/cli/src/agent.rs. Не редактировать тесты, эталоны, задания, журнал и рабочее дерево зависимостей. Проверки и сборки выполняет координатор.

К. Ревизия 0cb1d0f04eade50562487292f53f5146cb07734d (2.3.2), packages/util/src/npm.ts, packages/core/src/plugin/module.ts и packages/plugin/src/host.ts. Использовать настоящий Git через npm resolver установленного runtime с выбором ./server. Подмена локальным checkout или заранее установленным модулем исключена. Сохранить действующую изоляцию и прямые файлы, локальные каталоги и точный npm. Обновление веток, credentials, отказы зависимостей, reload и watching остаются за границами задачи.

Н. Закреплённая ревизия M0.25 и HTTP-репозиторий M0.26 подтверждены по отдельности. Выбор A при moving на B является составной проверкой. Новый Original не нужен.

## Публичный контракт 6-010 / M5.08.r03

Linux ARM64. Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и OPENCODE_TEST_GIT_REPOSITORY предоставляет координатор. Последний указывает на готовый bare-репозиторий только для чтения. Тест в приватной сети обслуживает его по HTTP на 127.0.0.1:49377 в /plugin.git/, регистрирует запросы и завершает свой сервер в finally. Изолированы /sandbox/markers, HOME, XDG и TMPDIR. Исключить внешние сети, учётные данные пользователя и запросы к моделям.

**G01.** Добавляется поддержка Git по HTTP(S) с полным 40-значным шестнадцатеричным идентификатором коммита, без данных аутентификации и строки запроса. Для открытия использовать

```text
git+http://127.0.0.1:49377/plugin.git#842e59aa907f9f3df28562388e1c80b351d598c9
```

**G02.** Проверить, что GET /plugin.git/info/refs публикует refs/heads/moving на B, коммит 3419ffc7c33fe2872e355c08082ca3eb7dc46f35. Отделить эту проверку от запросов приложения. В новом пустом профиле без метки git.json запустить bridge. Подставить существующий рабочий каталог и target из G01.

```text
$OPENCODE_RUST_BIN bridge --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST"
```

```jsonl
{"id":1,"op":"open","mode":"promise","directory":"ABS_WORKSPACE","plugins":["GIT_TARGET"]}
{"id":1,"ok":true,"result":{"mode":"promise"}}
```

На открытие отводится 60 секунд. Подтвердить реальные запросы приложения и получение материалов Git через HTTP. Количество и порядок запросов не фиксировать.

**G03.** До закрытия проверить пару установленных обычных файлов внутри приватного профиля по SHA-256 версии A.

```text
package.json be12c002e4b4c63c6848a3bf0d8fded43a52f55efbc592164debf8de27bcd4f5
server.js    7c358d9f569ca2bbd04705190afb51bde096cdcadb4f7718dcd6051d513d7ea5
```

В /sandbox/markers/git.json ожидается JSON `{"id":"fixture.remote.git","revision":"a","options":{}}`. У A и B одинаковая версия пакета 1.0.0. Вариант B отличается revision b и SHA-256 server.js 9be837870c79237911a16c38737932dc0bfcca7e219c345f75c86fd9ffe104ba.

**G04.** Передать `{"id":2,"op":"close"}`, ожидать `{"id":2,"ok":true,"result":null}`, exit 0. В течение 5 секунд ответ получен, дети завершены, обнаруженные профили opencode-rust-bridge-* внутри выделенного TMPDIR удалены. Очистка внешнего репозитория и метки приложением не требуется. У плагина нет финализатора. Тест очищает свой sandbox в finally.

**G05.** В отдельном пустом профиле выполнить

```text
$OPENCODE_RUST_BIN agent --db "$ABS_DB_FILE" --directory "$ABS_WORKSPACE" --base-url http://127.0.0.1:49377 --model fixture-unused --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST" --plugin-mode promise --plugin "$GIT_TARGET"
```

Получить `{"event":"ready","protocol":"m2a/2"}` в течение 70 секунд. Послать `{"id":1,"op":"close"}`, ожидать `{"id":1,"ok":true,"result":null}` и exit 0. Сессию и prompt не создавать. Установка здесь не требуется. Координатор повторит существующие проверки прямого файла, каталогов и точного npm.

### Ограничение G01 v1.1

| ID | Недопустимый вход |
|---|---|
| G01.BRANCH | `git+http://127.0.0.1:49377/plugin.git#moving` |
| G01.SHORT | `git+http://127.0.0.1:49377/plugin.git#842e59a` |
| G01.QUERY | `git+http://127.0.0.1:49377/plugin.git?fixture=1#842e59aa907f9f3df28562388e1c80b351d598c9` |
| G01.CREDENTIALS | `git+http://fixture:synthetic@127.0.0.1:49377/plugin.git#842e59aa907f9f3df28562388e1c80b351d598c9` |

При отключённой внешней сети и без Git-сервера в отдельном bridge последовательно послать четыре open с разными id. Ответы сохраняют id, содержат ok false и error.code INVALID_REQUEST. Текст сообщения не фиксировать. Затем обычный close, успешный null, exit 0. Для agent четыре отдельных запуска с остальными аргументами G05. Каждый возвращает exit 2, stderr содержит `error: INVALID_ARGUMENTS`, событие ready отсутствует. Ни один случай не должен установить плагин или создать метку. Сетевой сбой вместо ошибки валидации не принимается. Данные в последнем примере синтетические.
