# Implementation brief v1 — M0.32.r03.native-bedrock.credential-rotation

Preparation only. Production/accepted-helper writes NONE. Tester owns
rust/e2e/tests/bedrock-credential-rotation/. Coordinator qualification/reference/evidence/ledger.
BR01: Preserve IAMaccepted5/runtime4 first acquisition. Literal new AmazonBedrock
rotation composes shared-helper applicability to Mantle responses/chat, not extra N.
BR02: One configured model and retained route.auth, identical synthetic input twice.
BR03: Owned container endpoint returns still-valid2099 credentials A thenB;
cumulative requests1/2. No expirywait needed: per-request credential replacement.
BR04: Returned signatures use respective access key/token/SECRET, independently
verified fixed-request HMAC. No actual model/probe/cloud request.
BR05: Accepted proof/process/watch/dispatch unchanged; real scope<=10s, receiverstop,
TCP refusal<=3s, child<=30s/overall<=60s, exit/reap/root removal.
BR06: Immutable hash-bound readiness/runtime, strict+explicitparse gates,14IDs/budgets
and broaderfalseflags. No renewal-failure/recovery case. FirstfailedgateSTOP.

MissingN: IAM initial-only freshchildren cannot establish replacement through one
retained auth. defaultChain creates fromNodeProviderChain per evaluation; successful
fromHttp performs1request and destroys handler. Shared INI filePromises cache unless
ignoreCache: do NOT accept hot-profile disk reload. Controlled container rotation only.
Exact leaf budget/path history absent; coordinator reconcile aliases before reservation.

Private sources under rust/target/v2-baseline/:
packages/ai/src/protocols/utils/bedrock-auth.ts SHA31b6010a70bf76e4954df511598ab90c42879766349d9447e1182caaf19097b6;
packages/ai/src/providers/amazon-bedrock.ts SHAbeb4d682a7c2a077048e8f9187719dfd0a4a8899923d5521e7e51851ea8e7439;
packages/ai/src/providers/amazon-bedrock-mantle.ts SHA66bf0f0623056c1eb7793b3c9f4573d0d73b34f6081f1550cb59866da971ab42;
packages/ai/node_modules/@aws-sdk/credential-providers/package.json SHAb3b94876db0220d2b7e43f6daf55f07a1fc11aef7c88606fbc50dcbb5b7630d8 version3.1057.0.
node_modules/.bun/@aws-sdk+credential-provider-node@3.972.80/node_modules/@aws-sdk/credential-provider-node/dist-cjs/index.js SHA69fb5a842bb3426f2029149de0a123e2216f95540a7090823ddec2445a52e995;
node_modules/.bun/@aws-sdk+credential-provider-http@3.972.71/node_modules/@aws-sdk/credential-provider-http/dist-cjs/index.js SHAae4626cb8c8948c8c3f4deef29c4db037d2464adcfb88d63ed2eab39f21e9a29;
node_modules/.bun/aws4fetch@1.0.20/node_modules/aws4fetch/dist/aws4fetch.esm.mjs SHA3049cd99d00a2fb83ce0e77f0e6b3fb22c17d8e708b740821f906145a8f978e9;
node_modules/.bun/@smithy+core@3.33.2/node_modules/@smithy/core/dist-cjs/submodules/config/index.js SHA9baacc5d01f356ac128466faec6878d298a5598212e1adad6a6e527048fbb480.

Reuse specs/rust-m0r2-iam-qualification.json SHA0eaac85604e99f23885711150318e458e25794665fb7ce4f258792acec422115;
bedrock-config qualification SHAd1826276f9f0f2b2f323cc0294214c4c0986976a416f3cfc6447800c829faacf;
mantle-config qualification SHA5ce3863c995c24e5f9339d318139485f0ad8e8e9a729be9f08e2ab6190fcae6e.
