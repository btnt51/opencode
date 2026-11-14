# M0.31.r02 — Media declaration shapes

23existingmediaIDs/22protocolmodules; declaration K only. Metadata is source-
validated by the existing enumerator; public shapes are a separate syntax projection.
[Catalog](evidence/rust-m0r1-media-declaration-reconciliation/catalog1.json),
[public signatures](evidence/rust-m0r1-media-declaration-reconciliation/shapes1.json).

| ID | Kind / modality | Export / generic arguments | Disposition |
| --- | --- | --- | --- |
| `media:assemblyai-transcription` | queued / transcription | `protocol<Request, TranscriptionResponse, Token>`; `/witnesses/0` | matched declaration/shape K |
| `media:bfl-images` | queued / image | `protocol<Request, ImageResponse, Token>`; `/witnesses/1` | matched declaration/shape K |
| `media:cartesia-speech` | stream / speech | `protocol<Request, SpeechEvent, string | Uint8Array, State>`; `/witnesses/2` | matched declaration/shape K |
| `media:deepgram-speech` | stream / speech | `protocol<Request, SpeechEvent, Uint8Array, State>`; `/witnesses/3` | matched declaration/shape K |
| `media:deepgram-transcription` | inline / transcription | `protocol<Request, TranscriptionResponse>`; `/witnesses/4` | matched declaration/shape K |
| `media:elevenlabs-speech` | stream / speech | `protocol<Request, SpeechEvent, string | Uint8Array, State>`; `/witnesses/5` | matched declaration/shape K |
| `media:fal-images` | queued / image | `protocol<Request, ImageResponse, FalQueue.Token>`; `/witnesses/6` | matched declaration/shape K |
| `media:fal-video` | queued / video | `protocol<Request, VideoResponse, FalQueue.Token>`; `/witnesses/7` | matched declaration/shape K |
| `media:google-images` | inline / image | `protocol<Request, ImageResponse>`; `/witnesses/8` | matched declaration/shape K |
| `media:google-speech` | stream / speech | `protocol<Request, SpeechEvent, string, State>`; `/witnesses/9` | matched declaration/shape K |
| `media:google-transcription` | stream / transcription | `protocol<Request, TranscriptionEvent, string, State>`; `/witnesses/10` | matched declaration/shape K |
| `media:google-video` | queued / video | `protocol<Request, VideoResponse, Token>`; `/witnesses/11` | matched declaration/shape K |
| `media:meta-images` | inline / image | `protocol<Request, ImageResponse>`; `/witnesses/12` | matched declaration/shape K |
| `media:openai-images` | stream / image | `protocol<Request, ImageEvent, Frame, State>`; `/witnesses/13` | matched declaration/shape K |
| `media:openai-speech` | stream / speech | `protocol<Request, SpeechEvent, string | Uint8Array, State>`; `/witnesses/14` | matched declaration/shape K |
| `media:openai-transcription` | stream / transcription | `protocol<Request, TranscriptionEvent, Frame, State>`; `/witnesses/15` | matched declaration/shape K |
| `media:replicate-images` | queued / image | `protocol<Request, ImageResponse, Token>`; `/witnesses/16` | matched declaration/shape K |
| `media:runway-video` | queued / video | `protocol<Request, VideoResponse, Token>`; `/witnesses/17` | matched declaration/shape K |
| `media:stability-images` | inline / image | `protocol<Request, ImageResponse>`; `/witnesses/18` | matched declaration/shape K |
| `media:stability-upscale` | queued / image | `upscaleProtocol<UpscaleRequest, ImageResponse, Token>`; `/witnesses/19` | matched declaration/shape K |
| `media:xai-images` | inline / image | `protocol<Request, ImageResponse>`; `/witnesses/20` | matched declaration/shape K |
| `media:xai-video` | queued / video | `protocol<Request, VideoResponse, Token>`; `/witnesses/21` | matched declaration/shape K |
| `media:zai-images` | inline / image | `protocol<Request, ImageResponse>`; `/witnesses/22` | matched declaration/shape K |

Kinds9queued/8stream/6inline; modalities10image/5speech/4transcription/4video.
115base/pathfields retain29literal/38dynamic/48absent states. Null alone is
not absence. No dynamic path is executed or converted into an invented URL.
Fal binds helperToken; Stability image/upscale remain separate exports.
Pure type aliases/interfaces retain readonly/optional/union/generic signatures.
Schema values/classes retain declarative expressions and named dependencies;
inferred TypeScript structures are not flattened. Schema values and inferred
type aliases stay distinct. Frame/State and implementation callback bodies are
opaque with provenance. Missing return annotations stay unspecified; no guessed
inferred getter/default/validation/runtime/wire/effect result is supplied.
Named transitive schema dependencies retain identities; this is a bounded public
declaration catalog, not exhaustive implementation or runtime expansion.
M0.31 partial; next r03. Matrix968/1/969,M029/65,parents42/58/93 unchanged.
No broader provider/media/wildcard/operation/fullM0/native/Rust acceptance.
