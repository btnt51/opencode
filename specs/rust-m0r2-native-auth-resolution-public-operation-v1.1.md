# DIRECT public appendix v1.1 — 78 first-load cases

Part of both DR01–DR06 briefs, authored by analyst `original_plan_contract`.
This document defines expected observations; no execution or PASS is claimed.

## Public API

```ts
import {
  Alibaba, Anthropic, AnthropicCompatible, OpenAICompatible,
  Google, Azure, CloudflareAIGateway,
  AmazonBedrock, AmazonBedrockMantle,
  GoogleVertex, GoogleVertexChat, GoogleVertexMessages, GoogleVertexResponses,
  Cartesia, Stability, AssemblyAI, BlackForestLabs, ElevenLabs,
  Deepgram, Fal, TypeSafeAI, VercelAIGateway,
} from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { RequestExecutor } from "@opencode/ai/route/executor"
import { SpeechRequest } from "@opencode/ai/speech"
import { ImageRequest } from "@opencode/ai/image"
import { TranscriptionRequest } from "@opencode/ai/transcription"
import { EvaluationRequest } from "@opencode/ai/experimental/evaluation"
import { Media } from "@opencode/ai/media"
import { Effect, Config, ConfigProvider, Redacted } from "effect"
import { Headers } from "effect/unstable/http"
```

Use the named namespace exports above. `Auth.none` is a Definition value, not a
function. `Auth.headers(record)` returns a Definition. LLM facades expose
`route.auth.apply(AuthInput)`, not `load`. Each case has a fresh configure/selector,
fresh `ConfigProvider.fromEnv({env:firstLoadBindings})` and only its first execution.
Set synthetic process bindings before construction for eager cases; replace them
before apply where specified. Do not use module-default provider objects.

```ts
const cp = ConfigProvider.fromEnv({env: firstLoadBindings})
const result = await Effect.runPromise(
  model.route.auth.apply({
    request: {}, method: "POST", url: `${origin}/probe`, body: "",
    headers: Headers.fromInput({authorization: "OLD", "x-dr-keep": "KEEP"}),
  }).pipe(
    Effect.provideService(ConfigProvider.ConfigProvider, cp),
    Effect.result,
  ),
)
```

`Effect.result` returns `{_tag:"Success",success}` or `{_tag:"Failure",failure}`.
Headers are a public string-key record. Preserve only selected public error fields;
never inspect causes/stacks. OPT=`OPT`, E1=`ENV1`, E2=`ENV2`; unmentioned credential
bindings are absent. `Bearer(X)` replaces seed authorization with `Bearer X`.
`Header(n,X)` changes only n, keeping the seed, except Azure removes authorization.
All LLM capture counts are zero. All configure options include `baseURL:origin`.
Select `.model("dr")`, except Alibaba `qwen3.8-max`, Gateway `openai/dr`,
Vertex root `gemini-2.5-flash`, Bedrock/Mantle `amazon.nova-pro-v1:0`.

| Error | Exact public projection |
| --- | --- |
| CE | Failure `_tag:ConfigError`, `name:ConfigError`; message not fixed |
| MK | Failure `_tag:MissingCredentialError`, source `apiKey`, message `Missing auth credential: apiKey` |
| MV | Failure `_tag:MissingCredentialError`, source `value`, message `Missing auth credential: value` |
| PC-BR | Synchronous configure error `_tag:ProviderConfiguration`, provider `amazon-bedrock`, message `Amazon Bedrock bearer auth requires apiKey` |
| PC-BM | Same tag/provider; message `Amazon Bedrock Mantle bearer auth requires apiKey` |

## LLM oracle — 49 cases

Alibaba E1=`DASHSCOPE_API_KEY`, E2=`ALIBABA_API_KEY`:

| ID | Options/bindings | Expected |
| --- | --- | --- |
| AL01 | apiKey OPT; E1/E2 present | Bearer(OPT) |
| AL02 | apiKey Redacted.make(OPT); E1/E2 | Bearer(OPT) |
| AL03 | apiKey Config.redacted("DR_OPTION"); DR_OPTION=OPT; E1/E2 | Bearer(OPT) |
| AL04 | Same Config; DR_OPTION absent; E1/E2 | Bearer(E1) |
| AL05 | apiKey omitted; E1/E2 | Bearer(E1) |
| AL06 | apiKey empty string; E1/E2 | Bearer(E1) |
| AL07 | omitted; E1 empty, E2 present | Bearer(E2) |
| AL08 | omitted; both absent | CE |
| AL09 | Construct without env; first load E1 | Bearer(E1) |
| AL10 | auth=Auth.none; E1/E2 | Seed unchanged |
| AL11 | auth=Auth.headers({"x-dr-auth":"CUSTOM"}); E1/E2 | Seed plus x-dr-auth=CUSTOM |

For each triple below: 01 apiKey OPT plus own env E1; 02 omitted plus env E1;
03 omitted and env absent.

| IDs / namespace | Env | Expected 01 /02 /03 |
| --- | --- | --- |
| GO01–03 Google | GOOGLE_GENERATIVE_AI_API_KEY | Header(x-goog-api-key,OPT) /Header(x-goog-api-key,E1) /CE |
| AZ01–03 Azure | AZURE_OPENAI_API_KEY | Header(api-key,OPT) /Header(api-key,E1) /CE; successful cases remove authorization |

Compatible facades have no env fallback; provide their required baseURL.

| IDs / namespace | apiKey for 01 /02 /03 | Expected 01 /02 /03 |
| --- | --- | --- |
| OC01–03 OpenAICompatible | OPT /omitted /empty | Bearer(OPT) /MK /MK |
| AC01–03 AnthropicCompatible | OPT /omitted /empty | Header(x-api-key,OPT) /MK /MK |

CloudflareAIGateway E1=`CLOUDFLARE_API_TOKEN`, E2=`CF_AIG_TOKEN`:

| ID | Options/bindings | Expected |
| --- | --- | --- |
| CF01 | gatewayApiKey G, apiKey OPT; both env | Bearer(G) |
| CF02 | gatewayApiKey empty, apiKey OPT; both env | Bearer(E1) |
| CF03 | gateway omitted, apiKey OPT; both env | Bearer(OPT) |
| CF04 | Both options omitted; only E2 | Bearer(E2) |
| CF05 | Both options and env absent | CE |

AmazonBedrock BR01–04 and AmazonBedrockMantle BM01–04 always configure
`auth:"bearer",region:"us-east-1"`:

| Suffix | Inputs | Expected |
| --- | --- | --- |
| 01 | apiKey OPT; AWS_BEARER_TOKEN_BEDROCK=E1 | Bearer(OPT) |
| 02 | Construct with token BEFORE; first apply token AFTER | Bearer(BEFORE) |
| 03 | apiKey empty; token E1 | MV |
| 04 | apiKey and token absent | PC-BR /PC-BM respectively |

GoogleVertex root:

| ID | Inputs | Expected |
| --- | --- | --- |
| VR01 | apiKey OPT; GOOGLE_VERTEX_API_KEY=E1 | Header(x-goog-api-key,OPT) |
| VR02 | Construct/selector with express key BEFORE; first apply AFTER | Header(x-goog-api-key,BEFORE) |
| VR03 | apiKey empty | MV |
| VR04 | accessToken TOKEN; express env absent | Bearer(TOKEN) |

Vertex children: GoogleVertexChat VC01–02, GoogleVertexMessages VM01–02,
GoogleVertexResponses VS01–02: accessToken TOKEN /empty →Bearer(TOKEN) /MV.
VC03: Chat auth=Auth.none →seed unchanged. Never select default ADC/IAM.

Anthropic Settings AN01–02:
`Anthropic.model("dr",{baseURL:origin,authToken:"TOKEN"})`, then empty token.
Expected Bearer(TOKEN) /MV, despite ANTHROPIC_API_KEY being present.

## Opaque oracle — 29 cases

Each prefix has 01 apiKey OPT, 02 omitted +own env E1, 03 omitted +env absent.
Every configure opts includes `baseURL:origin,headers:{"x-dr-case":caseID}`.

| Prefix | Public selector | Request fields beyond model | Auth field/value | Env |
| --- | --- | --- | --- | --- |
| CA | Cartesia.configure(opts).speech("sonic-3") | SpeechRequest text DR, voice dr-voice | authorization Bearer X | CARTESIA_API_KEY |
| ST | Stability.configure(opts).image("core") | ImageRequest prompt DR | authorization Bearer X | STABILITY_API_KEY |
| AS | AssemblyAI.configure(opts).transcription("universal") | TranscriptionRequest audio below | authorization X | ASSEMBLYAI_API_KEY |
| BF | BlackForestLabs.configure(opts).image("flux-pro") | ImageRequest prompt DR | x-key X | BFL_API_KEY |
| EL | ElevenLabs.configure(opts).speech("eleven_multilingual_v2") | SpeechRequest text DR, voice dr-voice | xi-api-key X | ELEVENLABS_API_KEY |
| DG | Deepgram.configure(opts).speech("aura-2-thalia-en") | SpeechRequest text DR, no voice | authorization Token X | DEEPGRAM_API_KEY |
| FA | Fal.configure(opts).image("fal-ai/dr") | ImageRequest prompt DR | authorization Key X | FAL_KEY |
| TS | TypeSafeAI.configure(opts).experimental.evaluation("dr") | EvaluationRequest below | authorization Bearer X | TYPESAFE_API_KEY |
| VE | VercelAIGateway.configure(opts).experimental.evaluation("dr") | EvaluationRequest below | authorization Bearer X | AI_GATEWAY_API_KEY |

X=OPT/E1 for 01/02. VE04: only VERCEL_OIDC_TOKEN=E2 →Bearer(E2).
DG04: auth=Auth.none, DEEPGRAM_API_KEY=E1 →no authorization.

Construct requests with `{model,...fields}`. Assembly audio is
`Media.url(origin+"/unused.wav",{mediaType:"audio/wav"})`: a URL reference, not an
upload or earlier fetch. Evaluation:

```ts
new EvaluationRequest({
  model, state:"DR", questions:{q:{type:"boolean",instructions:"DR"}},
})
```

Owned `Bun.serve({hostname:"127.0.0.1",port:0,fetch})` records method, URL and
selected headers, then returns status 401 JSON `{"error":{"message":"DR_STOP"}}`.
No redirects/model responses. Genuine transport:

```ts
const program = Effect.gen(function* () {
  const executor = yield* RequestExecutor.Service
  const operation = model.route.kind === "queued"
    ? model.route.start(request, executor.execute)
    : model.route.generate(request, executor.execute)
  return yield* operation.pipe(
    Effect.provideService(ConfigProvider.ConfigProvider, cp), Effect.result,
  )
})
```

Evaluation instead calls `model.route.evaluate(request,executor.execute)`.
`RequestExecutor.Service` provides `execute(HttpClientRequest,middleware?)`.
Provide genuine `RequestExecutor.fetchLayer`, never substitute a service.

- Opaque01/02 and VE04: exactly one capture with expected credential, then Failure
  `_tag:"AI.Error"`, reason `_tag:"Authentication"`, reason.http.status=401.
- Opaque03: zero captures, Failure AI.Error, reason `_tag:"InvalidRequest"`,
  message beginning `Failed to resolve auth config:`. Other InvalidRequest fails.
- DG04: exactly one capture without authorization, then the same typed fixture401.

This boundary performs one fetch without retry/refresh; queued401 stops start
before polling. It qualifies first auth resolution, not full wire/decoding/lifecycle.

## Operation and cleanup

Clean env before imports; fresh synthetic process env and ConfigProvider per case.
Use owned `/tmp` XDG/TMPDIR/OPENCODE_TEST_HOME; never assign HOME/CODEX_HOME.
No proxy/cloud/user credentials, external network, default ADC/IAM or inference.
Dependency links only in owned test directory: @opencode/ai to baseline packages/ai,
effect to that package's node_modules/effect. No installs or nested dependency writes.

Python AST and own TS parse must pass before target. One Bun target ≤180s, parent
≤210s in private user/mount/PID/network namespace; only loopback, allowing loopback
broadcast routes. Persist each case before assertions. First mismatch stops.
Expected typed errors in this oracle are successful observations.

To include provided Layer release in scope timing:

```ts
program.pipe(
  Effect.ensuring(Effect.sync(recordCloseStart)), Effect.scoped,
  Effect.provide(RequestExecutor.fetchLayer),
)
```

Record end only after actual Promise settlement. Scope close ≤10s; missing timing
markers fail. Receiver stop(true) and an actual TCP listener refusal precede child
exit. Parent writes raw stdout directly to a file, polls without blocking readline,
uses bounded waits and owned PGID cleanup, reaps child and removes roots in finally
even on setup failure. Report first failure separately from cleanup outcomes.
