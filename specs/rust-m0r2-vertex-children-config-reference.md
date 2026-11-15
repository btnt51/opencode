# Vertex Chat, Messages и Responses: конфигурационный эталон

[Три независимых профиля](evidence/rust-m0r2-vertex-children-config/reference1.json),
VC01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Все имеют provider ID google-vertex, но отдельные namespace, route, budget и вердикт.

| API | Metadata | База по умолчанию при project=p, location=global | Options |
| --- | --- | --- | --- |
| Chat | vertex | https://aiplatform.googleapis.com/v1/projects/p/locations/global/endpoints/openapi | OpenAI15, без автоматических GPT5 defaults |
| Responses | vertex | та же | OpenResponses14, store:false/encrypted include, без встроенной compaction |
| Messages | anthropic | https://aiplatform.googleapis.com/v1/projects/p/locations/global/publishers/anthropic/models | Anthropic13, Vertex body/version adaptation |

configure сразу создаёт маршрут; выбор model не запускает ADC. Raw routes без base;
empty override откладывает ошибку до model endpoint guard. Chat/Responses всегда
используют глобальный host; Messages eu/us используют REP. Core plugin применяет
свой us-central1 default и regional eu/us host. Эти различия сохранены.

Определённый apiKey (даже пустой) отвергается первым. Ambient key не используется.
Прямой Config сохраняет route defaults; Settings rest — только providerOptions.
OAuth token/auth конфликтует после вычисления base; одна configure-фабрика разделяет
отложенную auth/client-promise definition между своими моделями.
Slash и flat import spellings различаются Core credential projection: non-key credential
даёт accessToken для slash и apiKey для flat. Это условный source-контракт, не результат
импорта или реального входа. Built-in loader и rewrite recognition также различаются.

[Проверки](evidence/rust-m0r2-vertex-children-config/checks1.json) — identity/member/anchor,
не runtime. [Акт](rust-m0r2-vertex-children-config-qualification.json) содержит независимые
вердикты. Реальные env/credentials/ADC/SDK/network/model/config/app/test не исполнялись.
Полные auth/catalog/wire/runtime и r01/M0.32 остаются открыты.
