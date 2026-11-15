# MiniMax и Mistral: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-minimax-mistral-config/reference1.json),
MM01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

MiniMax выбирает Messages по умолчанию. Messages/Chat/Responses имеют собственные
малые option domains; generic Settings нельзя считать пустым из-за неразвёрнутого
параметра типа в индексе. Chat задаёт только два compatibility flags, а его
`reasoning_split:true` возникает при отложенной подготовке body. Responses не
наследует store/include defaults OpenAI. Описанные в README правила thinking M2/M3
отделены от factory defaults и фактических наблюдений.

Mistral имеет собственные семь options, маршрут и протокол. Он применяет route
defaults при configure, MiniMax — при выборе модели. Оба сохраняют различие
direct Config/LanguageModelOptions и Settings: Settings rest становится options,
body — HTTP body. Пустая base приводит к model guard; auth загружается отложенно.
Четыре Core-контекста MiniMax выбирают slash wrappers, но не доказывают выбор CN
endpoint. Условный Core-контракт не означает runtime usability.

[Проверки](evidence/rust-m0r2-minimax-mistral-config/checks1.json) — identity/member/
anchor, семантику проверяет независимое ревью. [Акт](rust-m0r2-minimax-mistral-config-qualification.json)
фиксирует отдельные вердикты. K/source only; env/credentials/imports/config/effects/
network/models/apps/tests не исполнялись. Полные auth/catalog/wire/runtime и r01/M0.32 открыты.
