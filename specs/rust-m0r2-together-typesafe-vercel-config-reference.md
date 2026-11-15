# TogetherAI / TypeSafeAI / VercelAIGateway: конфигурационные эталоны

[Три независимых TV01–06 профиля](evidence/rust-m0r2-together-typesafe-vercel-config/reference1.json)
с отдельными бюджетами/вердиктами. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
README → закреплённые facade/route/schema/Core дают достаточный К-эталон;
новый Original запуск для этих конфигурационных утверждений не нужен.

TogetherAI LanguageModelOptions отличается от Settings: direct generation/HTTP/options
становятся route defaults, вложенные поля Settings остаются внутри providerOptions;
body и headers копируются поверхностно. Endpoint/auth задаются после direct rest.
Configured compatibility содержит ровно maxTokensField=max_tokens, supportsStore=false,
supportsStrictMode=false. Нет GPT/provider-option defaults. Пустой base проверяется
при создании LLM модели; raw route имеет no-op auth.

TypeSafe Options имеет пять полей; evaluation route system-one, provider typesafe-ai,
captured metadata typesafe. Vercel Options имеет тот же набор, но route vercel-evaluation
и собственные request gateway options. Deferred /systemone и /evaluate удаляют ровно
один конечный slash. Пустой base сохраняется при создании evaluation model.

TypeSafe фиксирует base/auth/HTTP при выборе модели. Vercel нормализует model HTTP
при выборе, а внутри evaluate строит URL, затем кодирует body, затем создаёт/применяет
auth. Model HTTP → request HTTP, deployment headers → merged HTTP headers → auth.
TypeSafe накладывает HTTP body на options и фиксирует model/state/questions, boolean
превращает в noul. Vercel фиксирует отдельное providerOptions=req.options и сохраняет
boolean. Эти карточки описывают source projection до encoding, а не успешный запрос.

В Core TogetherAI имеет native alias/builtin. Vercel SDK plugin применяется к
AISDK-classified @ai-sdk/vercel, отдельно от native evaluation module. Generic import
не доказывает evaluation invocation или невозможность импорта.

[Проверки](evidence/rust-m0r2-together-typesafe-vercel-config/checks1.json) проверяют
identity/members/bindings; независимое ревью устанавливает семантическую достаточность.
[Акт](rust-m0r2-together-typesafe-vercel-config-qualification.json) хранит отдельные
вердикты. К only, Н unobserved; source imports/config/effects/env/credentials/network/
models/apps/tests не выполнялись. Runtime/schema/wire/auth/discovery/catalog/loading/
lifecycle и весь r01/M0.32 остаются открытыми.
