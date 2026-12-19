# Реализация M5.03.r.meta-responses.text v1.1

База c1883f13a7, pin 0cb1d0f04e. Группа 42 имеет четыре общих случая. Профиль проверяется по семи записям и исходному коду 2.3.2 без нового запуска Original. Только rust/cli/src/** в rust/target/seq-refactor-worktree. Тесты пишет независимый tester, запуски проводит координатор.
PT01. Подключить оба экспорта Meta к meta-responses, HTTP/SSE /responses, Bearer, namespace meta. Использовать текущие openai_responses::{prepare_request,generate,stream} с явным selector. Не внедрять WS. Сохранить другие маршруты, в том числе /meta/messages.
PT02. Семь вариантов с полным body, usage и encrypted content. У Spark меняются ID в terminal snapshot, сопоставлять завершённые элементы по ID и позиции.
PT03. Только у Meta восстанавливать отсутствующие элементы terminal output по порядку, дополнять text-end annotations из message. Генерация картинок, поиск и tool loop вне этой задачи.
PT04. Raw opt-in, EOF с completed, прежние ограничения и обработка ошибок.
PT05. Подключить оба пакета stateless в доверенном внешнем конфиге. Сохранить авторизацию, запрет перенаправления ключей, M4, ограничения и прочие Responses. Без новых endpoint и CLI.


PT02 v1.1. Сохранить responseId и serviceTier auto обоих terminal events у семи записанных профилей. Изменить только тестовое ожидание.

## Публичный контракт M5.03.r.meta-responses.text v1.1

PT01–02. Публичные opencode_rust::openai_responses::{prepare_request,generate,stream}, reducer openai_chat::from_events. Selector
{"model":{"id":"muse-spark-1.3","provider":"meta","route":{"id":"meta-responses"}}}
Дословно скопировать из specs/evidence/rust-m5/6-003.meta-responses.text/ семь streams-text-with-{default,minimal,low,medium,high,xhigh,max}-reasoning.json в rust/cli/tests/fixtures/meta-responses/. Один параметризованный replay всех семи через свой HTTP /v1/responses, Bearer test. Prompt "What is 173 multiplied by 219? Reply with only the final integer." generation.maxTokens 1024. Default без reasoning options, остальные providerOptions.reasoningEffort по имени, только high дополнительно reasoningSummary:"auto". Полный body равен recorded request с store:false, encrypted include и stream:true, без лишних параметров.
Во всех случаях text 37887, finish stop, input/nonCached 23, cacheRead явный 0, cacheWrite отсутствует.

| Вариант | output | total | reasoningTokens |
|---|---:|---:|---:|
| default | 222 | 245 | 210 |
| minimal | 69 | 92 | 57 |
| low | 225 | 248 | 213 |
| medium | 251 | 274 | 239 |
| high | 338 | 361 | 311 |
| xhigh | 368 | 391 | 356 |
| max | 302 | 325 | 290 |

Полная raw usage в usage.providerMetadata.meta, одинаковая usage в результате, terminal events и reducer. Reasoning metadata сохраняет точные streamed item ID/encrypted bytes. Никаких повторных логических частей из terminal snapshot. Полная reducer.reasoning для high равна "Applying multiplication and returning the result under abstract output constraints." Для остальных она пустая, при этом encrypted reasoning part сохраняется. Не требовать reasoning непосредственно у generate.

PT03. Отдельный HTTP ответ содержит только
{"type":"response.completed","response":{"id":"resp_terminal","output":[{"type":"message","id":"msg_terminal","role":"assistant","status":"completed","content":[{"type":"output_text","text":"Terminal text","annotations":[{"type":"url_citation","url":"https://example.invalid/a","title":"A"}]}]}]}}
Результат Terminal text, ровно одна текстовая часть. text-end и reducer part сохраняют providerMetadata.meta.itemId msg_terminal и точный массив annotations. URL только данные.

PT04. Default дословно с [DONE] и отдельно без него с completed. Оба успешны. Raw содержит все исходные JSON frames в порядке перед производными событиями, без [DONE]. Отфильтрованный поток равен обычному. generate с includeRaw и без равны. Сохранить incomplete-stream, 64 KiB/1 MiB limits и recovery. Общие classifiers и Meta Messages повторит координатор.

PT05. Отдельный product test обоих пакетов @opencode/ai/providers/meta и @opencode/ai/providers/meta/responses, доверенный внешний CONFIG, muse-spark-1.3, loopback и синтетический key. Можно использовать прежний публичный product driver/CLI. POST /api/experimental/generate/text с {"prompt":"UNIQUE_TEXT","model":{"providerID":"FIXTURE_META","id":"alias"}} возвращает 200 {"data":{"text":"UNIQUE_ANSWER"}} и реальный /v1/responses с правильными headers/model. Сохранить Session/document snapshots, отсутствие переноса ключа при redirect и cleanup. Без generation override max_output_tokens равен 256.

Писать только rust/cli/tests/{meta_responses_text.rs,test_meta_responses_product.py,fixtures/meta-responses/}. Из product rust/cli координатор запустит
```sh
cargo test --release --locked --offline --test meta_responses_text --test open_responses_text --test openai_responses_text --test xai_responses_text --test alibaba_chat_text
python3 tests/test_meta_responses_product.py -v
python3 tests/test_open_responses_product.py -v
```

Уточнения PT03–05. Для text-end и соответствующей текстовой части reducer аннотации сохраняются в providerMetadata.meta.annotations вместе с providerMetadata.meta.itemId. Превышение лимита возвращает LIMIT_EXCEEDED без ключа и большого входного маркера, EOF без terminal в пределах лимита возвращает PROVIDER_PROTOCOL / InvalidProviderOutput / incomplete-stream. Короткий полный terminal без завершающего LF успешен. Сравнить байты внешнего OPENCODE_CONFIG и ROOT/opencode.json до генерации, после неё и после закрытия. Для контрольной сессии сравнить полные data сессии, истории, inbox и списка сессий до и после генерации.

PT02 v1.1. Для всех семи записей у step-finish и finish сравнить providerMetadata целиком с {"meta":{"responseId":"RECORDED_RESPONSE_ID","serviceTier":"auto"}} по соответствующему ID. Для PT03 поле serviceTier отсутствует. Метаданные terminal отделены от raw usage.
