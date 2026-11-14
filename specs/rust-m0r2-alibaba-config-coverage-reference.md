# Alibaba: полный конфигурационный source-контракт

[Семь групп покрытия](evidence/rust-m0r2-alibaba-config-coverage/coverage3.json) и
[публичный индекс полей/типов](evidence/rust-m0r2-alibaba-config-coverage/field-index3.json)
задают конечный профиль Config/default/precedence Alibaba для M0.32.r01.
Baseline: `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

| Группа | Установленный контракт |
| --- | --- |
| REGIONS | Шесть документированных регионов, четыре shared hosts, workspace formula |
| PRESENCE | Все absent/defined/empty классы location; пустой URL отвергается на этапе модели |
| API | Chat/model alias, Messages, Responses, API-specific defaults и полный URL override |
| DEFAULTS | Direct Config: generation/options/headers/HTTP body/query и их объединение |
| SETTINGS | Плоские Settings, перезапись body/http/options, двойная роль generation и reserved slots |
| AUTH-SELECTION | Lazy credential fallback при failure, включая missing/empty, без загрузки credentials |
| CORE-PRECEDENCE | Реальный config→registry→model путь, порядок источников и символические URL templates |

Индекс охватывает все именованные поля Config, Settings connections, route defaults,
GenerationOptions, HttpOptions и трёх API-option типов. Открытый request-key домен
разобран по reserved/default/rest правилам; вложенные формы опубликованы как типы,
без тел функций. Передача неизвестного ключа не доказывает поддержку wire/service.

Settings `generation` сохраняет generation default и одновременно попадает в generated
providerOptions. Вложенные `http` и `providerOptions` перезаписываются, но их исходные
значения остаются вложенными options. Reserved id/provider/metadata/transport/compact
могут менять direct AI descriptor; factory identity остаётся alibaba. Endpoint заменяется
Alibaba endpoint. Схемы символических bindings не объявлены сериализуемой конфигурацией.

Все новые результаты — К по документации и исходникам. Source identities/member sets/
anchors проверены [механически](evidence/rust-m0r2-alibaba-config-coverage/checks3.json);
семантика и полнота требуют независимого ревью. Original, callbacks, transport,
credentials и URL resolution не исполнялись. `${HOST}` использует только гипотетические
bindings, не реальные переменные окружения. Принятые M0.27 наблюдения не доказывают Alibaba.

Девять прежних листьев переиспользованы без изменения истории. [Акт приёмки](rust-m0r2-alibaba-config-coverage-qualification.json)
отдельно задаёт итоговый статус этого профиля. Auth lifecycle, каталог/model selection,
wire/runtime и остальные 42 конфигурационных профиля остаются своим задачам.
M0 — 30/65, родители — 43/58/92, CLI matrix — 968/1/969; весь M0.32 остаётся открыт.
