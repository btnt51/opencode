# Anthropic и AnthropicCompatible: конфигурационный эталон

[Два самостоятельных профиля](evidence/rust-m0r2-anthropic-config/reference1.json)
имеют отдельные budgets/cards/verdicts. Общие types, route и Core доказательства
переиспользуются. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Native Anthropic фиксирует identity/baseURL по умолчанию и добавляет lazy fallback
на ANTHROPIC_API_KEY. Compatible требует baseURL, допускает custom provider и не имеет
ambient key fallback. Settings authToken выбирает bearer. Оба заданных key/token
вызывают собственную ошибку до configure/baseURL validation, включая пустые строки.

Config сохраняет route defaults; Settings rest идёт только в providerOptions.
Thinking enabled имеет две объявленные формы бюджета; строгий XOR или приоритет обоих
alias не утверждается. max_tokens32000/transition effort high принадлежат protocol
lowering, не defaults фабрики. Raw routes export отличается от configured factory.
Deferred beta path зависит от фактического request.model.provider, не namespace.

Core alias @ai-sdk/anthropic для этих контекстов ведёт к native Anthropic, не Compatible.
Credential mapping/templates/ingestion описаны условно. Common rewrite не переносится
автоматически на нераспознанный direct Compatible specifier; это не утверждение
о невозможности загрузки модуля. Каталог/доступность/credentials не наблюдались.

[Механические проверки](evidence/rust-m0r2-anthropic-config/checks1.json) подтверждают
идентичность/поля/якоря; source review отдельно проверяет семантику и полноту.
Все новые результаты К, без запусков модулей/config/effects/env/credentials/network/
models/tests. [Итоговый акт](rust-m0r2-anthropic-config-qualification.json) задаёт
отдельные статусы профилей. Весь r01/M0.32 остаётся открыт: M0 30/65,
родители43/58/92,матрица968/1/969.
