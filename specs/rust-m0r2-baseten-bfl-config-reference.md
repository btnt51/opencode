# Baseten и BlackForestLabs: конфигурационный эталон

[Два самостоятельных source-профиля](evidence/rust-m0r2-baseten-bfl-config/reference2.json)
имеют отдельные budgets/cards/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Baseten LanguageModelOptions сохраняет direct route defaults; Config alias не объявлен.
В отличие от других OpenAI фасадов, автоматические store/reasoning/include/verbosity
не добавляются даже для gpt-5.2. Пустая base сохраняется в configure, но model selector
выдаёт ProviderConfigurationError. Endpoint/auth фиксируются после extras; Settings
rest превращается только в providerOptions. Legacy mapping зависит от provider context.

BlackForestLabs — queued image facade; Settings/LLM model не объявлены. Config использует
пять именованных полей; request options отделены от defaults. Model ID сохранён;
start path зависит от model ID, status/result используют pollingURL из token.
Пустая base сохраняется при model construction, без утверждения успешного запроса.
BFL media capabilities/body/decoder/download/lifecycle остаются downstream.

Оба auth strategy lazy; Baseten bearer с BASETEN_API_KEY fallback, BFL raw x-key с
BFL_API_KEY fallback. HTTP и общие публичные типы переиспользованы только в указанных
границах. Нет утверждений о фактических credentials/catalog/network/runtime.
[Проверки](evidence/rust-m0r2-baseten-bfl-config/checks2.json) относятся к идентичности,
полям и якорям; независимый source review проверяет семантику.
[Итоговый акт](rust-m0r2-baseten-bfl-config-qualification.json) фиксирует вердикты отдельно.
Новых application/module/config/effect/env/credential/network/model/test вызовов нет.
Весь r01/M0.32 открыт; M0 30/65, родители43/58/92, матрица968/1/969.
