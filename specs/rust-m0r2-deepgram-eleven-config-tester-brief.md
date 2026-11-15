# Deepgram/ElevenLabs — public tester brief v1

Independent M0.32.r01.provider-deepgram.config-coverage and
M0.32.r01.provider-elevenlabs.config-coverage,attempt2/14 each,DE01–06 separately. Planfirst,
await READY/exact publicoperation/allowlist. Bounded read/hash only;no rawsource/implementation
brief/helpers/scripts/introspection/imports/API/env/credentials/.aws/recordings/network/models/
apps/tests/edits. Firstfailure STOP affectedleaf,sharedsetup both. SourceK,N unobserved.

DE01: Both Config apiKey/auth/baseURL/headers/http,configure{}. No Settings/LLM facade. Explicit
Auth.Definition vs optional string/redacted/config key,typed alternatives. HTTP body unknownrecord,
headers/query stringrecords;exact publicschema pointers required. Optionalrequestoptions/openkeys:
Deepgramspeech encoding:string known linear16/mulaw/alaw/mp3/opus/flac/aac;container:string known
wav/ogg/none;sampleRate/bitRate:number,mip_opt_out:boolean,tag:string. Deepgramtranscription
smart_format/punctuate/paragraphs/utterances/filler_words/numerals/mip_opt_out:boolean;
detect_language:boolean|string[];keyterm:string[];diarize_model:string known latest/v1/v2;
tag:string|string[]. Eleven outputFormat:string;voice_settings optional stability/similarity_boost/
style:number,use_speaker_boost:boolean;seed:number;apply_text_normalization:string known auto/on/off.
All nestedmembers optional. Knownoutputformats preserve MP3 22050_32,24000_48,44100_{32,64,96,128,192};
PCM/WAV {8000,16000,22050,24000,32000,44100,48000};ulaw_8000/alaw_8000;
Opus48000_{32,64,96,128,192}. Suggestions,not closedrestrictions.

DE02: Deepgram provider/base deepgram/https://api.deepgram.com,speechstream route/protocol
deepgram-speech,path /v1/speak;transcriptioninline deepgram-transcription,/v1/listen.
Eleven provider/base elevenlabs/https://api.elevenlabs.io,speechstream elevenlabs-speech.
Voice a/b,stream+timestamps→/v1/text-to-speech/a%2Fb/stream/with-timestamps;generate without
 timestamps omitsbothsuffixes. IDs unchanged;explicitbase nullishly retained;emptybase survives
modelconstruction,no requestsuccessclaim.

DE03: Deepgram omittedformat/options adds no encodingquery. Map mp3→mp3,wav→linear16/wav,
pcm→linear16/none,opus/flac/aac→sameencoding. Explicit encoding/container wins;native extras
cannot override fixed speech model/format/sample_rate/bit_rate/speed projections.
Transcription smart_formattrue and absentlanguage detect_languagetrue;requestproviderOptions
can override. Eleven default mp3_44100_128;pcm/wav/opus→pcm_24000/wav_24000/opus_48000_64;
explicitoutputFormat wins. Request-only expectedprojections,not configdefaults/observations.
Deepgramspeech voice/language/instructions/timestamps unsupported;transcription prompt/speakers
unsupported;Eleven instructionsunsupported,voice required,streamingWAV rejected. Declared
requestvalidation boundary only,no tests executed.

DE04: Extra Config generation/providerOptions/provider/id/endpoint do not becomecontrols.
Selectortiming HTTPnormalization/lazyauth. Deployment→modelHTTP→requestHTTP precedence.
Deepgram optionfailure→DEEPGRAM_API_KEY,Authorization Token;Eleven optionfailure→ELEVENLABS_API_KEY,
raw xi-api-key. Explicitauth wins;empty/undefined mayfallback,no credentialloadclaim.

DE05/06: No declaredCore LLMadapter is boundary,not importfailure. Independentverdicts;EVERY
publicdiffhunk and seven-file proofs. Preserve15profiles/11guards/history/193parents43/58/92,
M030/65,matrix968/1/969. Fullr01/M0.32/runtime remainopen.
