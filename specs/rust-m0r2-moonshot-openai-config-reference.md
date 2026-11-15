# Moonshot и OpenAI: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-moonshot-openai-config/reference1.json),
MO01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Moonshot: provider ID moonshotai, metadata moonshot, default Chat; отдельные
Chat/Messages/Responses options и compatibility. Документированные K3/K2.x defaults
не объявлены factory injections или фактическими наблюдениями. Generic Settings
отделён от эффективных параметров каждого wrapper.

OpenAI: endpoint/auth задаются до selector defaults, поэтому совместимые дополнительные
поля маршрута имеют собственный порядок применения. GPT-5 defaults зависят от точных
строковых условий; Responses сохраняет raw encrypted include и возможности compaction.
Query-параметры LLM и media, Settings headers и providerOptions описаны раздельно.
Image/speech/transcription и imageGeneration имеют свои option shapes; Config
generation/providerOptions не становятся media defaults. Model-dependent request
validation, WebSocket/compaction и hosted-tool execution остаются downstream.

Core OpenAI provider-конфигурация описана для гипотетического распознанного ChatGPT
контекста; OAuth lifecycle, catalog/model gating и session hooks не принимались.
Built-in loading, native classification и automatic rewrite не приравнены друг к другу.

[Проверки](evidence/rust-m0r2-moonshot-openai-config/checks1.json) — identity/member/
bindings, семантика проверяется отдельно. [Акт](rust-m0r2-moonshot-openai-config-qualification.json)
фиксирует независимые вердикты. K/source only; env/credentials/imports/config/effects/
recordings/network/models/apps/tests не исполнялись. Полные r01/M0.32/runtime открыты.
