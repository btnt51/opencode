# OpenCodeZen и OpenRouter: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-zen-openrouter-config/reference1.json),
ZR01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Native OpenCodeZen предоставляет только experimental.evaluation: Options из пяти
полей, fixed provider opencode и SystemOne. OpenRouter предоставляет Chat и отдельный
evaluation. Его routing/plugin/request/evaluation option domains описаны полностью;
их нельзя подменять OpenAI options или превращать в evaluation Config defaults.

Evaluation URL формируется отложенно через /systemone, без LLM model base guard.
Разделены model/request HTTP, deployment headers и поздний auth. OpenRouter usage
defaults, type guards, unknown rest, cache/reasoning projections относятся к body
preparation, не factory defaults и не фактическому исполнению запросов.

Реальные Core-этапы раздельны: OpenRouter legacy headers и plugin headers; OpenCode
remote registry merge и условный public key. Общий provider ID не означает, что
registry автоматически настраивает native Zen evaluator. Remote retrieval, OAuth,
catalog, policy/websearch/session lifecycle остаются downstream.

[Проверки](evidence/rust-m0r2-zen-openrouter-config/checks1.json) — identity/member/
bindings, семантика проверяется независимо. [Акт](rust-m0r2-zen-openrouter-config-qualification.json)
фиксирует отдельные вердикты. Source K only; imports/config/effects/actualenv/credentials/
recordings/network/models/apps/tests не исполнялись. Полные r01/M0.32/runtime открыты.
