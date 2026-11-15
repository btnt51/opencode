# Deepgram/ElevenLabs — implementation brief v1

Analyst original_plan_contract. Independent M0.32.r01.provider-deepgram.config-coverage and
M0.32.r01.provider-elevenlabs.config-coverage,attempt2/14 each,DE01–06 separately. Coordinator
docs/data only specs/rust-m0r2-deepgram-eleven-config-*,matching evidence,2counters/leaves/
7notices. Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Preserve15profiles/
11guards/193parents43/58/92,M030/65,matrix968/1/969. Firstfailure ends affectedattempt,
sharedsetup both. No imports/config/effects/env/credentials/.aws/recordings/network/models/apps/tests.

DE01: Both Config exactly apiKey/auth/baseURL/headers/http,optional configure{}. Directauth
Auth.Definition vs optional string/Redacted<string>/Config credential,typed neveralternatives.
No Settings/LLM facade. Bind exact accepted HTTP shape:body unknownrecord,headers/query string
records. Requestoptions separate,optional/openkeys. Deepgram speech encoding/container/
sampleRate/bitRate/mip_opt_out/tag;transcription smart_format/punctuate/paragraphs/utterances/
detect_language/keyterm/diarize_model/filler_words/numerals/mip_opt_out/tag. Eleven speech
outputFormat/voice_settings/seed/apply_text_normalization. Exact nestedtypes/knownsuggestions,
not closedstringenums. Preserve full declared outputformat suggestions via public pointer.

DE02: Deepgram speech stream route/protocol deepgram-speech,/v1/speak;transcription inline
route/protocol deepgram-transcription,/v1/listen;provider deepgram,base https://api.deepgram.com.
Eleven speech stream route/protocol elevenlabs-speech,provider elevenlabs,base https://api.elevenlabs.io.
Deferred path /v1/text-to-speech/<encodedvoice> +/stream ifstream,then /with-timestamps ifrequested.
Model IDs unchanged,no automaticselection. Override wins nullishly;emptybase survives media
modelconstruction,no LLM guard/no successfulrequestclaim.

DE03: Deepgram omittedformat/options adds no encodingquery. Explicit encoding/container win
format map mp3→mp3,wav→linear16/wav,pcm→linear16/none,opus/flac/aac→sameencoding. Speech native
queryextras before fixed model/format/sample_rate/bit_rate/speed. Transcription smart_formattrue,
absentlanguage detect_languagetrue;providerOptions overlaydefaults. Eleven outputformat default
mp3_44100_128,pcm/wav/opus→pcm_24000/wav_24000/opus_48000_64;explicit wins. Request-only
projections,not factory defaults/runtime. Validationowneddownstream:Deepgramspeech unsupported
voice/language/instructions/timestamps;transcription prompt/speakers;Eleven instructions,
missingvoice/streamingWAV rules. No decoder/runtime expansion.

DE04: Named Config reads ignore extra generation/providerOptions/reserved routekeys. Selectors
construct auth/base/HttpOptions.make;configure/provider declarations do not loadcredentials.
Deploymentheaders→modelHTTP→requestHTTP;auth application follows headerassembly at execution.
Deepgram explicit auth else lazy option→DEEPGRAM_API_KEY failurefallback,Authorization Token.
Eleven explicit auth else option→ELEVENLABS_API_KEY failurefallback,raw xi-api-key. Empty/
undefined mayfallback;no actual env/credentialreads.

DE05: No located Core native LLM mapping/Settings adapter/provider-specific builtinplugin.
Declaration boundary,not categorical import/runtime unavailable;genericloader separate.
Do not borrow LLM configproof. Media/catalog/authlifecycle/wire remain downstream.

DE06: Independent publicQA/semantic source review,EVERY diffhunk and seven-file proofs,
not equal counts. Sourcecfg components only;fullr01/M0.32/runtime stayopen. No mandatory
runtime gap identified. Technicalclosure providers/protocols,speech/transcription/media-model/
media-route/auth/HTTP helpers,Core mapping/pluginregistry. Preserve histories/budgets.
