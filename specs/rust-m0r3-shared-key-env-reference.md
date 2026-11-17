# r03 shared key/env — границы применимости

Source/reuse leaf принят на попытке **1/14**. [Акт](rust-m0r3-shared-key-env-qualification.json).

Для 37 native namespaces управление OAuth login/refresh по умолчанию — source N/A.
Это граница владения, а не отсутствие аутентификации или запрет пользовательского
OAuth. Native Azure/OpenAI/XAI не приравниваются к одноимённым Core integrations.

| Namespace | Declared ID | DIRECT first-resolution reuse |
| --- | --- | --- |
| Alibaba | alibaba | literal |
| Anthropic | anthropic | literal |
| AnthropicCompatible | anthropic-compatible | literal |
| AssemblyAI | assemblyai | literal |
| Azure | azure | literal |
| Baseten | baseten | composed |
| BlackForestLabs | black-forest-labs | literal |
| Cartesia | cartesia | literal |
| Cerebras | cerebras | composed |
| CloudflareAIGateway | cloudflare-ai-gateway | literal |
| CloudflareWorkersAI | cloudflare-workers-ai | composed |
| DeepInfra | deepinfra | composed |
| DeepSeek | deepseek | composed |
| Deepgram | deepgram | literal |
| ElevenLabs | elevenlabs | literal |
| Fal | fal | literal |
| Fireworks | fireworks | composed |
| Google | google | literal |
| Groq | groq | composed |
| Meta | meta | composed |
| MiniMax | minimax | composed |
| Mistral | mistral | composed |
| Moonshot | moonshotai | composed |
| OpenAI | openai | composed |
| OpenAICompatible | openai-compatible | literal |
| OpenAICompatibleResponses | openai-compatible | composed |
| OpenCodeZen | opencode | composed |
| OpenRouter | openrouter | composed |
| Replicate | replicate | composed |
| Runway | runway | composed |
| Stability | stability | literal |
| TogetherAI | togetherai | composed |
| TypeSafeAI | typesafe-ai | literal |
| VercelAIGateway | vercel-ai-gateway | literal |
| XAI | xai | composed |
| ZAI | zai | composed |
| ZAICodingPlan | zai-coding-plan | composed |

Все auth/limits pointers и исходные хэши сохранены в
[inventory-v1](evidence/rust-m0r3-shared-key-env/inventory-v1.json). Четыре Vertex
и два Bedrock namespaces исключены: они имеют отдельные задачи renewal/rotation.

## Переиспользованные наблюдения

Auth-v1.5 K01–05 — реальные generic owned-key ввод, хранение, повторные аккаунты,
валидация и отмена. Префикс K в этих case IDs не обозначает source-only доказательство.
I07 подтверждает сохранение между standalone invocations для command method; это
не буквальный standalone key login. Alibaba CD N01–N05 подтверждают ровно пять
synthetic registered-Integration env-фаз; они не заменены native DIRECT или key cases.
Общие правила Core lookup сохраняют K-классификацию.

DIRECT-привязки сохранены по namespace: первый load/result/absence, с прежними
literal/composed различиями. Повторяющиеся case IDs — ссылки на прежние наблюдения,
а не новые отдельные исполнения каждого namespace. Renewal, повторные изменения
environment и все provider-sites этим не принимаются.

## Сохранённые обязательства

Explicit custom auth remains caller-owned only where the accepted per-profile public API exposes it; no uniform override API, no default managed OAuth inference, and no equivalence with Core Azure/OpenAI/XAI integrations.

Полный roster содержит 14 leaf IDs, из которых только shared-key-env относится к
этому акту. Остальные 13 остаются обязательствами; whole r03/M0.32/Epic false.
Новых запусков Original и runtime-тестов — 0. Общие счётчики: M0 30/65,
родители 43/58/92, CLI 968/1/969. Публичная QA и source/provenance-ревью CLEAR подтвердили эти границы.

[Ревью](evidence/rust-m0r3-shared-key-env/review1.json) проверило 300 хэш-ссылок
и 111 сопоставлений. Нового lifecycle execution acceptance этот leaf не добавляет.
Стори1-006 продолжается: **1/14 leaves**, весь эпик **5/174**.
