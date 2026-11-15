# Google и Google Vertex: конфигурационные эталоны

[Два независимых source-профиля](evidence/rust-m0r2-google-config/reference2.json) имеют
отдельные cards/budgets/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Google сохраняет direct LLM defaults перед fixed endpoint/key auth;четыре media selectors
получают только auth/base/headers/http,без Config generation/providerOptions. Полные Gemini
и media optiontypes отделены от request-body/framing/runtime. Raw Gemini route имеет default
base/no-op auth;empty LLMbase modelguard,empty media base сохраняется в descriptor.

Vertex root model-only,с metadata vertex. Model-time apiKey конфликт/definedtunedreject
предшествуют endpoint/OAuth/modelguard. Пустой definedkey не включает ExpressdefaultURL,
но выбирает keyauth;явный token/auth подавляет ambientkey. Project/location/host выражены
полными syntheticbinding cases,без actualenv. Emptybase bypasses requireProject then guard.
Settings key/token guard и rest-only options отделены от directConfig typedalternatives.
Labels/serviceTier body/header и реальный Core plugin template/activation/helper-host
различия описаны как source projections. Vertex childprofiles не принимаются за root.

[Проверки](evidence/rust-m0r2-google-config/checks2.json) подтверждают identity/members/anchors;
семантику проверяет независимое ревью. [Итоговый акт](rust-m0r2-google-config-qualification.json)
фиксирует отдельные вердикты. Нет imports/config/effects/actualenv/credential/ADC/network/model/
app/test вызовов. Catalog/auth/wire/labels/header/media/ADC/runtime и весьr01/M0.32 открыты.
M0 30/65;родители43/58/92;матрица968/1/969.
