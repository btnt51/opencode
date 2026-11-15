# Fal и Fireworks: конфигурационные эталоны

[Два независимых source-профиля](evidence/rust-m0r2-fal-fireworks-config/reference2.json)
имеют отдельные cards/budgets/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Fal Config имеет пять namedfields и image/video queuedselectors без Settings/LLM facade.
Requestoptions и validationownership отделены от Config defaults. Submit /${model.id}
не нормализует prefix;status/result/cancel берутся из token,методcancel PUT. Transport
absolute/relative handling описан отдельно,без квалификации polling/lifecycle/policy.
Auth — lazy Authorization Key с FAL_KEY fallback;emptybase сохраняется в mediamodel.

Fireworks сохраняет directrest defaults перед fixed endpoint/auth;Settingsrest только options.
Configuredcompatibility задаёт лишь supportsPromptCacheKeytrue;нет выдуманныхfalseflags или
автоматических GPT5defaults. Rawroute имеет defaultbase/no-opauth без configuredoverride.
LegacyCorecontext fireworks-ai отличается от factoryIDfireworks;alias contextual,не global.
Общие Baseten cards/types/Core proof применяются только в совпадающих Fireworks границах.

[Проверки](evidence/rust-m0r2-fal-fireworks-config/checks2.json) подтверждают sourceidentity/
members/anchors;семантику проверяет независимое ревью. [Итоговый акт](rust-m0r2-fal-fireworks-config-qualification.json)
фиксирует отдельные вердикты. Новых application/module/config/effect/env/credential/network/
model/test вызовов нет. Media/LLM wire/auth/catalog/lifecycle и весьr01/M0.32 открыты.
M0 30/65;родители43/58/92;матрица968/1/969.
