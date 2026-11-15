# Groq и Meta: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-groq-meta-config/reference4.json),
GM01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Groq объявляет собственные пять options, metadata openai, route groq-chat и пять
compatibility fields. Deferred GPT-OSS prefix branch описан без исполнения lowering.
Meta по умолчанию выбирает Responses; Chat/Messages имеют отдельные compatibility
и defaults. Config/Settings options16, Responses/Chat result options14, Messages7.
Никакие из этих наборов не подменяются OpenAI15 или всеми Anthropic13.

Direct Config (тип LanguageModelOptions) и Settings различаются: Settings rest становится
providerOptions, а body — HTTP body. Meta image наследует только base/auth/headers/http.
Hosted-tool helpers webSearch/imageGeneration описаны как декларации, без исполнения.
Пустая LLM base вызывает model guard; пустая media base сохраняется в descriptor.
Raw routes имеют no-op auth, configure создаёт отложенную bearer strategy.
Core Groq global alias и Meta context slash aliases отделены от generic loading.

[Проверки](evidence/rust-m0r2-groq-meta-config/checks4.json) подтверждают identity/member/
anchor, семантику — независимое ревью. [Акт](rust-m0r2-groq-meta-config-qualification.json)
содержит отдельные вердикты. K only; реальные env/credentials/imports/config/network/
models/apps/tests не исполнялись. Wire/auth/catalog/runtime и весь r01/M0.32 открыты.
