# M0.31.r04 — Provider/media loading boundaries

270scopedsource files+4manifests; declaration/source K only.
[Boundary contracts](evidence/rust-m0r1-provider-loading-boundaries/contracts2.json),
[site/source/conditional inventory](evidence/rust-m0r1-provider-loading-boundaries/sites2.json).

| ID | Entrypoint/context | Kind | Disposition |
| --- | --- | --- | --- |
| `AUTH-GOOGLE` | Google Vertex oauth/ADC | deferred literal dependency | source K; runtime unobserved |
| `AUTH-AWS` | Bedrock default credential chain | deferred literal dependency | source K; runtime unobserved |
| `NATIVE-BUILTINS` | Provider.loadPackage builtin selection | 46 literal provider module imports | source K; runtime unobserved |
| `NATIVE-NORMALIZE` | Provider.packageName | source name normalization | source K; runtime unobserved |
| `NATIVE-RESOLVE` | Provider.loadPackage generic path | computed resolution/acquisition/import | source K; runtime unobserved |
| `NATIVE-CACHE` | Provider.importPackage | computed loader callback and validation | source K; runtime unobserved |
| `SDK-FACTORY` | loadSDKFactory legacy factory path | computed package acquisition/import | source K; runtime unobserved |
| `PROVIDER-SDK-CALLBACK` | createProviderPlugin sdk hook | deferred supplied loader callback | source K; runtime unobserved |
| `PROVIDER-DEFERRED` | Builtin provider-plugin SDK/discovery callbacks | literal provider dependency imports or SDK factory delegation | source K; runtime unobserved |
| `PROVIDER-AUTH-HELPERS` | Provider OAuth/local auth callbacks | deferred builtin helper imports | source K; runtime unobserved |
| `PLUGIN-ENTRY` | Plugin Host.resolve/load | computed entrypoint resolution and module delegation | source K; runtime unobserved |
| `PLUGIN-LOAD` | PluginModule.load | local/package acquisition and server-module load | source K; runtime unobserved |
| `PLUGIN-DEFINITION` | PluginModule default definition adaptation | schema declaration and effect/promise adaptation | source K; runtime unobserved |
| `PLUGIN-SOURCE` | createPluginSources.read/localSource | source fingerprint cache and prepared evaluation | source K; runtime unobserved |
| `RUNTIME-MAPPING` | Runtime conditional aliases | manifest source mappings | source K; runtime unobserved |
| `RUNTIME-BUN` | Util Bun importModule/resolveModule | computed native import and Bun resolver | source K; runtime unobserved |
| `RUNTIME-NODE` | Util Node importModule/resolveModule | VM import bridge and scoped native resolution | source K; runtime unobserved |
| `RUNTIME-WORKERD` | Util workerd unavailable adapter | declared unsupported load/resolve | source K; runtime unobserved |
| `SOURCE-BUN` | Plugin Bun prepareSource | dependency scan and cache invalidation before native load | source K; runtime unobserved |
| `SOURCE-NODE` | Plugin Node prepareSource | resolver hook and versioned local URL graph | source K; runtime unobserved |
| `SOURCE-PACKAGE` | missingPackageTarget tracking aid | derived dependency path classification | source K; runtime unobserved |
| `SDK-MEMORY` | SdkPlugins.Service.register | in-memory supplied definition registration | source K; runtime unobserved |
| `SDK-EFFECT` | Effect SDK plugin entrypoint | in-memory registration function exposure | source K; runtime unobserved |
| `SDK-PROMISE` | Promise SDK create/plugin/instances | adapter import plus supplied-definition registration | source K; runtime unobserved |
| `SDK-DISPATCH` | Core AISDK language/SDK dispatch | Location-layer cached SDK/model selection | source K; runtime unobserved |
| `NPM-DEPENDENCIES` | Npm service acquisition infrastructure | deferred parser/arborist/fs/pacote dependencies | source K; runtime unobserved |
| `PROMISE-ADAPTER-IMPORTS` | Promise adapter effect activation | deferred protocol metadata imports | source K; runtime unobserved |

123scoped sites;46builtin literaltargets all join acceptedr03 concrete subpaths.
239files have no recognized scoped callsite; semantic non-loading/unsupported
entrypoint cards remain explicit. Static imports are not counted as dynamic imports.
Native process-local Promise cache, ADC closure cache, local source fingerprint cache
and host SDK-definition store are distinct. Rejection/cleanup/order claims are source
expectations only; no runtime observation is supplied by these source records.
AISDK locationLayer language hits return before validation/options/hooks; SDK hits
skip runSDK. SDK is stored before later language construction; language after success.
Native model-function validation differs from legacy firstcreate export selection.
Plugin module.default object validation differs from supplied SDK definitions.
Util default→Bun; plugin-source default→Node. Workerd declares loading unavailable.
Node adapter explicit extension fallback is a separate stage from AI export-pattern
substitution; no blanket extension/import/platform support follows.
External dependency identities/constraints are not installed file/version evidence.
Repo targets outside the frozen domain have identity refs only, not recursive analysis.
No imports/install/auth/network/runtime/plugincompatibility/model requests performed.
M0.31partial,next r05; matrix968/1/969,M029/65,parents42/58/93 unchanged.
