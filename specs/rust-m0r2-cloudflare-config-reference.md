# Cloudflare Gateway и Workers AI: конфигурационные эталоны

[Два независимых source-профиля](evidence/rust-m0r2-cloudflare-config/reference1.json),
каждый с отдельными cards/budget/verdict. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Оба требуют accountId или baseURL. Truthy base приоритетна; native helper кодирует account.
Gateway Settings с defined emptybase теряет account fallback, Workers сохраняет его.
Raw Gateway routes сохраняют OpenAI/Anthropic endpoints и no-op auth; configured facade
заменяет base/auth. Raw Workers endpoint отсутствует и model guard выдаёт ошибку.

Gateway выбирает Responses/Messages/Chat по исходному префиксу и отдельно нормализует ID.
Responses наследует storefalse/encryptedinclude/endpoint+triggercompact;Messages не имеет
compact и использует /messages с deferred versionheader;Chat storedefault отсутствует.
Gateway игнорирует прямой generation, Workers сохраняет rest defaults перед fixed endpoint/auth.
Settings rest остаётся options. Metadata имеет разные типы direct/Settings,consumed как JSONheader;
codec delegation/failurestage указаны без обещаний всех malformed/runtime исходов.

Auth lazy,bearer,со своими orderedfallback chains. Gateway failed gatewayApiKey не возвращается
к apiKey. Оба встроенных Core plugins описаны отдельными hypothetical stage cards:Gateway
form truthy precedence,Workers nullish account precedence и unencoded legacy endpoint.
Фактической интеграции/credentials/catalog/wire/compaction исполнения здесь не квалифицируют.
[Проверки](evidence/rust-m0r2-cloudflare-config/checks1.json) подтверждают identity/member/anchors;
семантику и полноту проверяет независимое ревью. [Итоговый акт](rust-m0r2-cloudflare-config-qualification.json)
содержит независимые вердикты. Новых app/module/config/effect/env/credential/network/model/test
вызовов нет. Source K не закрывает весьr01/M0.32. M0 30/65,родители43/58/92,матрица968/1/969.
