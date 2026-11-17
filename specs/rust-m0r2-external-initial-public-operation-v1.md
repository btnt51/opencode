# Public case/API operation v1 — EX01–06

Read v1a consumption/result/watchdog/counter specification and v1b disposal placement.
Use twelve fresh children and genuine public application/provider composition.

## Imports and graph

```ts
import { createEmbeddedRoutes } from "@opencode/server/routes"
import type { ServerOptions } from "@opencode/server/options"
import { AISDK } from "@opencode/core/aisdk"
import { Integration } from "@opencode/core/integration"
import { Location } from "@opencode/core/location"
import { LocationServiceMap } from "@opencode/core/location-service-map"
import { Model } from "@opencode/core/model"
import { Plugin } from "@opencode/core/plugin"
import { Provider } from "@opencode/core/provider"
import { AbsolutePath } from "@opencode/schema/schema"
import { Effect, Layer } from "effect"
import { HttpServer } from "effect/unstable/http"
import { file, write } from "bun"
```

```ts
const options = {
  database: { path: ":memory:" },
  models: { fetch: false, snapshot: true },
  config: { directory: ownedConfig, file: ownedConfigFile, project: false },
  fs: { filewatcher: false, fff: false },
} satisfies ServerOptions
const application = createEmbeddedRoutes(options).pipe(
  Layer.provide(HttpServer.layerServices),
)
const ref = Location.Ref.make({ directory: AbsolutePath.make(ownedCwd) })
```

Obtain LocationServiceMap.Service,provide locations.get(ref) to innercase operation,
yield Plugin.awaitActivation there. Provide application to outer operation and close
actual Effect.scoped. Exact markers inside BOTH providers per v1b. Never inspect
constructed service context or substitute services.

## Language cases

```ts
const aisdk = yield* AISDK.Service
const model = Model.Info.make({
  ...Model.Info.default(Provider.ID.make(providerID), Model.ID.make(modelID)),
  package: packageSpecifier,
  settings,
})
const outcome = yield* aisdk.language(model).pipe(Effect.result)
```

COHERE: providerID external-cohere,modelID command-r-plus,package aisdk:@ai-sdk/cohere,
settings {apiKey:"OWNED_COHERE",baseURL:"http://127.0.0.1:9/v1"}. Success fields:
provider cohere.chat,modelId command-r-plus,specificationVersion v3.

Factory cases: providerID external-owned,modelID external-model,package
Provider.aisdk(ownedFileURL),settings {marker:"EXTERNAL_MARKER"}. FACTORY_OK actual
module exports createOwned(options),return SDK.languageModel(id),whose returned
model has provider owned.external,modelId external-model,specificationVersion v3.
Generation/stream methods record+fail if called; never invoke them. Counter I/O and
module cases per v1a. Missing-module selects absent ownedfile,no npm package lookup.

FACTORY_NO_EXPORT: only nonfactory value export. FACTORY_NONCALLABLE: createOwned=42.
FACTORY_THROWS: recordsfactory then throwsownederror. DISPATCH_UNSUPPORTED: existing
owned module's plain file:// URL without aisdk: prefix. Cases3–7 Effect Failure:
outcome.failure._tag AISDK.InitError and .providerID external-owned. Only those public
error fields,no dependency-specific cause/message/stack assertions.

## Authorization cases

```ts
const integration = yield* Integration.Service
const attempt = yield* integration.oauth.connect({
  integrationID: Integration.ID.make(integrationID),
  methodID: Integration.MethodID.make(methodID),
  answer,
})
// Capture public attempt metadata/probe own callback only.
yield* integration.oauth.cancel({
  integrationID: Integration.ID.make(integrationID),
  attemptID: attempt.attemptID,
})
```

| Case | Integration/method | Answer |
| --- | --- | --- |
| AUTH_DIGITALOCEAN | digitalocean/browser | {} |
| AUTH_GITLAB | gitlab/pkce | {instanceUrl:"https://gitlab.com"} |
| AUTH_OPENAI | openai/chatgpt-browser | {} |
| AUTH_POE | poe/browser | {} |
| AUTH_SNOWFLAKE | snowflake-cortex/browser | {account:"owned-account"} |

Require nonempty attemptID,modeauto,authorization URL with redirect_uri. Decode via
URL.searchParams.get,require HTTP +localhost/127.0.0.1 +numeric port saved beforecancel.
Probe http://127.0.0.1:<port>/external-unmatched with connection closure ->404; cancel;
real TCP codeECONNREFUSED. Five intentional404requests,not every internal app socket.
Never visit external authorization URL or sendcode/token; no OAuth completion claim.

## Owned inputs and check operation

Before imports: fresh own cwd/home/config/data/cache/state/tmp/bin/log/repos,empty
config file,clean XDG/TMPDIR/OPENCODE_TEST_HOME. No inherited secrets/proxies/envfiles/
configoverrides; neverassignHOME/CODEX_HOME. API pathsabsolute andLocationexplicit.
No target fallback to hostnamespace. Rawproof beforevalidation/targets per v1a.

Own links @opencode/server/core/schema ->corresponding
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/*; effect and @types/bun
->serverpackage node_modules/effect and node_modules/@types/bun. Actualsymlink+
canonicaltarget checks,no installs/storewrites. Strictconfig runneronly,strict/noEmit/
skipLibCheck true,ESNext/Preserve/Bundler,typesbun,libsESNext/DOM/DOM.Iterable.
Package typecheck command: bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json.
OwnPythonAST,BunTS+fixtureJSparse withouttargetimports; every commandreceipt before
assertion. Coordinatoronly gates,including own python3 -m unittest test_adapter.py,
launcher --check --attempt1 thenprivate --run --attempt1 fromrust/e2e,rootbunruncheck.
