# MiniMax и Mistral: source-профили приняты

Независимые MM01–06 для M0.32.r01.provider-minimax.config-coverage и
M0.32.r01.provider-mistral.config-coverage, каждый на попытке1/14.
43 проверки identity/member/anchor и семь insertion proofs — PASS;
независимая public documentary QA — PASS, source semantic review — CLEAR по каждому.
[Эталон и границы](rust-m0r2-minimax-mistral-config-reference.md).
[Акт](rust-m0r2-minimax-mistral-config-qualification.json).

MiniMax: default Messages и три собственных option domains, generic Settings и
раздельные wrappers; Responses без defaults OpenAI, Chat с двумя compatibility
flags и отложенным reasoning_split. Документированные M2/M3 thinking rules не
объявлены фактическими наблюдениями или factory defaults. Mistral: собственные
семь options и протокол, без facade compatibility/default helpers. Разделены
selector-time MiniMax и configure-time Mistral, direct/Settings и Core mappings.
K/source only; actualenv/credentials/imports/config/effects/network/models/apps/tests
не исполнялись. Полные auth/catalog/wire/runtime и r01/M0.32 открыты.

Приняты28 из43 source-конфигурационных профилей; остаются15.
M0 30/65, родители43/58/92, матрица968/1/969. Далее — следующий provider source inventory.
