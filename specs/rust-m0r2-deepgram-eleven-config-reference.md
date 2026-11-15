# Deepgram и ElevenLabs: конфигурационные эталоны

[Два независимых source-профиля](evidence/rust-m0r2-deepgram-eleven-config/reference2.json)
имеют отдельные cards/budgets/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Оба Config содержат пять именованных полей без Settings/LLM model facade. Extra generation/
providerOptions/routecontrols не передаются. Selectors выбирают base nullishly,создают lazy
auth и нормализуют HTTP;emptybase сохраняется в media model без обещания успешного запроса.

Deepgram предоставляет speech stream /v1/speak и transcription inline /v1/listen;оба Token
auth с DEEPGRAM_API_KEY fallback. ElevenLabs speech использует voice-encoded path с stream/
with-timestamps suffixes и raw xi-api-key с ELEVENLABS_API_KEY fallback. Полные request-option
типы и knownsuggestions сохранены отдельно от Config. Deepgram omittedformat не injects
encoding;MP3 providerdefault не объявляется фабричным значением. Eleven outputformat map и
request-only validation описаны как отложенные source projections,не runtime acceptance.

[Проверки](evidence/rust-m0r2-deepgram-eleven-config/checks2.json) относятся к identity/members/
anchors,семантика проверяется независимым ревью. [Итоговый акт](rust-m0r2-deepgram-eleven-config-qualification.json)
фиксирует отдельные вердикты. Нет app/module/config/effect/env/credential/network/model/test
вызовов. Core LLM adapter не объявлен,что не означает невозможность generic import/runtime.
Auth/catalog/media body/query/framing/decoder/lifecycle и весьr01/M0.32 остаются открыты.
M0 30/65;родители43/58/92;матрица968/1/969.
