# DeepInfra и DeepSeek: конфигурационные эталоны

[Два независимых source-профиля](evidence/rust-m0r2-deep-config/reference2.json) имеют
отдельные cards/budgets/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
DeepInfra удаляет trailing slashes и обеспечивает точный suffix /openai. Emptybase или
slash-only превращаются в relative /openai,который сохраняется в model descriptor;успешный
запрос не утверждается. DeepSeek сохраняет suppliedbase nullishly,но пустой base выдаёт
ошибку при model selection. Raw routes сохраняют свои defaultbases/Auth.none и не получают
configured-model compatibility overrides автоматически.

У DeepInfra явно заданы max_tokens/reasoning_content/supportsStorefalse/prompt-cache;
у DeepSeek только max_tokens/supportsStorefalse. Другие flags не объявляются false.
Оба сохраняют direct defaults перед fixed endpoint/auth,Settings rest только в options.
GPT5 defaults не добавляются. Auth lazy,bearer,с собственным environment fallback name.
Baseten default/Settings карточки и общие public types/Core proof переиспользуются только
в совпадающих границах;URL/identity/compatibility/aliases сверены по собственным исходникам.

[Проверки](evidence/rust-m0r2-deep-config/checks2.json) относятся к sourceidentity/members/
anchors;семантику проверяет независимое ревью. [Итоговый акт](rust-m0r2-deep-config-qualification.json)
фиксирует отдельные вердикты. Новых application/module/config/effect/env/credential/network/
model/test вызовов нет. Auth/catalog/wire/runtime и весьr01/M0.32 открыты.
M0 30/65;родители43/58/92;матрица968/1/969.
