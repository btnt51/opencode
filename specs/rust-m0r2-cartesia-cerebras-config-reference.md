# Cartesia и Cerebras: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-cartesia-cerebras-config/reference2.json),
с отдельными budgets/cards/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Cartesia предоставляет speech facade; Config имеет пять именованных полей, без LLM
Settings. Request speech options описаны отдельно. Версия Cartesia-Version2026-08-14
переопределяется deployment/model/request HTTP слоями. Path выбирается отложенно:
/tts/sse для stream или timestamps, иначе /tts/bytes. MP3/PCM defaults — request-only
проекции, без исполнения речи или квалификации decoder/format/voice/lifecycle.

Cerebras LanguageModelOptions сохраняет direct defaults, но не добавляет GPT5 defaults.
Его compatibility задаёт max_tokens/reasoning, supportsStore=false и prompt-cache support.
Endpoint/auth фиксируются после extras; Settings rest остаётся providerOptions. Пустая
base допускает configure, затем model guard выдаёт ProviderConfigurationError.
Core alias @ai-sdk/cerebras и реальный plugin header описаны отдельными stage cards:
X-Cerebras-3rd-Party-Integration=opencode для точного native package.

Оба auth strategy lazy с bearer и собственными fallback names. Общие публичные типы и
эквивалентные defaults/Settings карточки Baseten переиспользованы в указанных границах;
Cerebras identity/compatibility/alias/plugin проверяются по собственным исходникам.
[Механические проверки](evidence/rust-m0r2-cartesia-cerebras-config/checks2.json) дополняют
независимые documentary QA и semantic source review. [Итоговый акт](rust-m0r2-cartesia-cerebras-config-qualification.json)
содержит вердикты отдельно. Новых application/module/config/effect/env/credential/network/
model/test вызовов нет. Source K не закрывает auth/catalog/wire/media runtime или весь
r01/M0.32. M0 30/65; родители43/58/92; матрица968/1/969.
