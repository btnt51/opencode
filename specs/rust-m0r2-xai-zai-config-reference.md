# XAI / ZAI / ZAICodingPlan: конфигурационные эталоны

[Три отдельных XZ01–06 профиля](evidence/rust-m0r2-xai-zai-config/reference3.json)
имеют независимые бюджеты и вердикты. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Документация → закреплённые декларации/factory paths дают достаточный К-эталон.
Старые callable-configure/image-only фразы README расходятся с object selectors и
Chat exports; точные declarations и ZAI API table разрешают это без нового запуска.

XAI по умолчанию Responses, отдельно Chat/image/video. Собственный options type
переопределяет contextManagement как optional never; inherited OpenAI shape не
разрешает здесь in-band compaction. Responses задаёт store:false/encrypted include,
endpoint-only compaction и optional channel rotation 24 минуты. Это source capabilities,
не результаты соединения/continuation/compaction. Chat объявляет header по promptCacheKey.

ZAI и Coding Plan имеют разные provider IDs, общий metadata key zai и собственные
семь Chat options. Coding дополнительно Messages и Responses с отдельными base URLs;
generic Settings сохраняет выбранный Options type, default Chat. Нет GPT helpers,
подстановки API по prefix модели или автоматической инъекции model reasoning defaults.

Direct generation/HTTP/options становятся LLM route defaults; Settings rest остаётся
в providerOptions. Headers передаются, body поверхностно копируется. Endpoint/auth
задаются после direct rest. Media получает только base/auth/headers/HTTP, не generation/
providerOptions defaults. Пустой LLM base проверяется при model; media его сохраняет.
Явный auth имеет приоритет; lazy fallback XAI_API_KEY или ZAI_API_KEY не исполнялся.

XAI изображения inline, видео queued; ZAI изображения inline; Coding не имеет media.
Deferred paths/token classes отделены от request validation и lifecycle. Core global
XAI mapping и contextual ZAI aliases не смешаны; XAI plugin задаёт transport только
как existing??websocket в registry stage. OAuth migration/login/refresh остаются открытыми.

[Проверки](evidence/rust-m0r2-xai-zai-config/checks3.json) охватывают identity/members/
bindings; независимое source review оценивает семантику. Отдельные вердикты — в
[акте](rust-m0r2-xai-zai-config-qualification.json). К only, Н unobserved; source imports/
config/effects/env/credentials/recordings/network/models/apps/tests не запускались.
43/43 source profiles не закрывают fullr01/M0.32/M0 или runtime.

Source/current attempt3; подготовки1/2 не опубликовали source package и не дошли до QA.
