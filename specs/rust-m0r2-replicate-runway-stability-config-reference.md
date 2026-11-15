# Replicate / Runway / Stability: конфигурационные эталоны

[Три отдельных профиля](evidence/rust-m0r2-replicate-runway-stability-config/reference1.json)
RS01–06 имеют независимые бюджеты и вердикты. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Документация README → закреплённые
декларации и фактический путь конфигурации дают достаточный К-эталон; нового запуска
Original для этих конфигурационных утверждений не требуется.

Все Config содержат apiKey/auth/baseURL/headers/http. Request providerOptions
отделены от настроек deployment. Непредусмотренные generation/provider/id/endpoint
не становятся controls. Явный auth имеет приоритет; иначе задан lazy bearer с
provider-specific fallback. Replicate/Runway создают auth и нормализуют HTTP при
выборе модели; Stability — при configure и переиспользует deployment в селекторах.

Replicate image — очередь replicate-images; official owner/name и version IDs
имеют разные deferred start paths, исходный ID не переписывается. Prefer:wait=60
задаёт вызывающий код. Runway video — очередь runway-video, выбор пути video →
frames → text, заголовок версии 2024-11-06. Stability image — inline; sd3-prefixed
ID выбирает suffix sd3, upscale() — отдельная очередь с фиксированным creative.

Конфликты одинаковых ключей: protocol headers → Config.headers → model HTTP →
request HTTP. Encoding/auth следуют позже. Пустой base сохраняется при создании
модели; LLM endpoint guard к media не приписывается. Открытые request option types
и строковые подсказки не превращаются в закрытую валидацию. Deferred routes/tokens/
cancel declarations не доказывают выполнение запросов и lifecycle.

В Core не найдено именованных mapping/builtin/plugin для этих трёх media factories.
Generic import path отделён от LLM module.model invocation; отсутствие builtin не
доказывает невозможность импорта. Реальная интеграция не принята.

[Проверки привязок](evidence/rust-m0r2-replicate-runway-stability-config/checks1.json)
дополнены независимыми публичным QA и source review, отдельные вердикты — в
[акте](rust-m0r2-replicate-runway-stability-config-qualification.json).
Только К, Н не наблюдалось. Source imports/config/effects/env/credentials/network/
models/apps/tests не запускались. Media wire/validation/lifecycle, auth/catalog/
discovery/loading и весь r01/M0.32 остаются открытыми.
