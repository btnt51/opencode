# Coordinator/reviewer lifecycle guide v1 — analyst preparation

Current dispatch note: this guide was prepared while Bedrock was pending. All14 families are now accepted; Bedrock qualification accepted8/runtime7 is frozen in source-gate1 and candidate1. The historical preparation table below is not a pending blocker.

No mandatory r03 runtime gap apparent beyond Bedrock completion. Covered permits
explicit source K plus applicable shared N; sourceN/A is relative to leaf operation,
not denial of provider capability. Never invent14observedcloudlogins.

| Family | Acquisition/token | Persistence | Renewal/expiry/errors | Migration |
|---|---|---|---|---|
| shared-key-env | Corekey/env K+sharedN; native37 sourceapplicability/first-resolutionreuse, callercredentials | Corestoredkeys AuthN; nativecallerowned |37defaultmanagedOAuthN/A; customcallerowned, noautomatickeyrotation |leafN/A |
| azure-cli | CoreOAuthinvocation/tokenconversion K+genericcommandN; actualazlogin/accountcacheexternal | CoreK+genericpersistN; AzureCLIcacheexternal | Corerefreshdispatch/CLIcache K+sharedpersist/errorN, noliteralAzurecache/rotation |N/A |
| digitalocean-browser | browser/callback/parse K,literalbegin/404/cancel N,sharedcompletion N |Corecomposed |Integrationrefreshabsent N/A;expiredresolutionK,noautodeletion |N/A |
| github-copilot-device | device/token/entitlement K+sharedN |Coreprimarycomposed |PRIMARYIntegrationrefreshN/A; downstreamsubscriptionexchange/cache/renewal SEPARATEOWNER, neverblanketN/A; primaryexpiry/error K+sharedN |N/A |
| gitlab-pkce | PKCE/callback/exchange K+literalbegin/sharedcompletionN |Corecomposed |refresh/request/cache/coalescing K+Console replacement/failure N, noliteralGitLabrefresh |N/A |
| openai-browser | callback/exchange/claims K+literalbegin/sharedcompletionN |Corecomposed |refresh/metadata/expiry K+Console sharedN, noliteralOpenAIrefresh |N/A |
| openai-headless | polling/exchange/claims K+sharedN, NOLITERALheadlessrun |Corecomposed |refresh/expiry/errors K+sharedN; attempt/storedexpiry distinct |N/A |
| poe-browser | callback/exchange/parse K+literalbegin/sharedcompletionN |Corecomposed |EXISTINGexpiryguard; serverrenewalN/A, futureunchanged/expirederror/noautodelete; ConsolefailureretentionN |N/A |
| snowflake-browser | account/PKCE/callback/exchange K+literalbegin/sharedcompletionN |Corecomposed |refresh/tokenfallback/expiry/envbypass K+sharedN; noliteralrefresh/envbypass |N/A |
| xai-device | devicepoll/token K+sharedN |Corecomposed |refresh/fallback/expiry/errors K+sharedN; noliteraldevice/refresh |separatemigrationleaf |
| xai-browser-migration | noacquisition/tokenexchange inTHISleaf, xai.devicecard |LITERAL2realgraphs/FILEDBpreservation |norenewal inTHISleaf; linkxai.device, notprovider-absence |Native5 exact2methodchanges/3controls |
| vertex-adc-renewal | priorADCinitialN+sameauthrenewalN |externalADCcallerowned,noCoreDB |Native8 expiry/replacement/cache; K+initialfailureN, norenewalfailureN |N/A |
| bedrock-rotation | priorIAMN+PENDINGsameauthA-BsigningN |externalcallerowned,noCoreDB |perapplyreplacementK+pendingN, initialerrorsreuse; nohotprofile/expirycrossing |N/A |

Nine composed-provider authority directories under specs/evidence/rust-m0r3-/facts-v1.json:
K /facts, N /reuse, IDs /authorities; qualification binds hashes/sourceproof/projections.

| Directory | K IDs | N exactauthority/cases |
|---|---|---|
| azure-cli |A01–09 |AUTH_V15 C01,C02,C03,C04,C05,C06,I07,O01,O02,O04 |
| digitalocean-browser |D01–07 |EXTERNAL AUTH_DIGITALOCEAN; AUTH_V15 O01,O05,O02,O04,I07 |
| github-copilot-device |G01–09 |AUTH_V15 O01,O05,O02,O04,I07; CONSOLE_QUAL7 OC01,OC03,OC05 |
| gitlab-pkce |L01–11 |EXTERNAL AUTH_GITLAB; AUTH_V15 O01,O05,O02,O04,I07; CONSOLE_QUAL7 OC01,OC05 |
| openai-browser |OBK01–10 |EXTERNAL AUTH_OPENAI; AUTH_V15 O01,O05,O02,O04,I07; CONSOLE_QUAL7 OC01,OC05 |
| openai-headless |OHK01–10 |AUTH_V15 O01,O02,O03,O04,O05,I07; CONSOLE_QUAL7 OC01,OC05 |
| poe-browser |POK01–10 |EXTERNAL AUTH_POE; AUTH_V15 O01,O05,O02,O04,I07; CONSOLE_QUAL7 OC05 |
| snowflake-browser |SFK01–12 |EXTERNAL AUTH_SNOWFLAKE; AUTH_V15 O01,O05,O02,O04,I07; CONSOLE_QUAL7 OC01,OC05 |
| xai-device |XDK01–12 |AUTH_V15 O01,O02,O03,O04,O05,I07; CONSOLE_QUAL7 OC01,OC05 |

Qualification projections: DO accepted_literal_projection. GitLab/OBbrowser/Poe/
Snowflake accepted_literal_projection + accepted_console_projection. Copilot
accepted_console_projection. Headless/XAI accepted_shared_projection. OpenAIboth/XAI
accepted_native_projection APPLICABILITYONLY; Poe/Snowflake accepted_compatibility_projection
genericcompatibility, notdedicatednativeexecution. EXTERNALaccepted8/runtime7 literal
begin/404/cancel/refusal/cleanupONLY. Consoleaccepted7/runtimeorigins4/5, notliteralprovider.

Other5cards:
Shared qualification inventory/accepted_projections/reused_Core_cases. Historical
inventory coreReuse AuthK01–05/I07 andAlibabaN01–05; nativeRows37/excludedNativeIDs6.
PublicQA getsapprovedprojections, notrawrows.
Console qualification source_contract/runtime/runtime_reuse/reused_cases_validation;
aggregate7 SHA67e4f4d675556a76997cae5c51ca01b8c48dba9f58d742f818827154b7ea2722.
Migration raw_runtime_observation/runtime_origin5/runtime/saved_validation; accepted9,
aggregate9 SHA1c0f9a868270aa2c1bb057a4f79d77fa021a27e363260ccb93d0878c9826994e.
Vertex facts/source_proof/runtime_origin8/runtime; accepted8, aggregate8
SHAda5277fee5929b7939979bd59b9df0a804a4d094cb310541984845a24dd16505.
Bedrock finalrefs MUSTfreezeAFTERacceptance, no inventedfutureorigin.

Use actualqualifications keys/hashes; never synthesize missingkeys or derive runtime
origins from acceptedattempt. Cross-referencexai.device for migrationN/A login/renewal.
Nativepersistence callerowned externalmaterial/noCoreoperation; this erasesnothing.
Any contradictory/missing required binding remains namedgap, notsourceKrelabeledN.
