# M0.34.r02 inline media body/result/error v1.0

- IL01 covers exactly six inline cards: media:deepgram-transcription, media:google-images, media:meta-images, media:stability-images, media:xai-images, media:zai-images. Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; M0.34.r01 accepted at attempt 2.
- IL02 uses Deepgram JSON URL transcription, four JSON image requests and Stability multipart prompt. Query values are decoded strings; Meta uses explicit baseURL. Do not assert encoding order or multipart boundary bytes.
- IL03 compares exact selected result projections, preserving Deepgram word/timing/language/usage, URL versus bytes sources, MIME type and selected Meta format. Image usage/notices and Deepgram segments are absent. No fetch or actual image claims.
- IL04 verifies each same-route schema-valid empty result yields the exact InvalidProviderOutput route, message and compact original body; twelve outcomes total.
- IL05 all six are inline, with neither stream nor queued lifecycle obligations asserted here.
- IL06 inputs and outputs are source-constructed K witnesses. No provider execution, remote downloading or physical effects are qualified. Parent and epic remain open.

Plan first. Read only approved manifest decode inputs and hash opaque hashOnly files. Compare exact structured rows and actual output pointers against frozen expected values. Python3 standard library only. Review prose scope manually. No writes, provider/tool/runtime calls, source decoding or optional checks. Stop after first required failure.
