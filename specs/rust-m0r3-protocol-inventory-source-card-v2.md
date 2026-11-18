# Private source guide v2 — M0.33.r01

Source-only. Trace actual request lowering and parser init/step/finish; usage/cache/reasoning need response mappings, not only option declarations. Distinguish validation/provider-event/transport errors and continuation state. EOF/cancel include protocol terminal/onHalt plus transport/framing/scope release; absent onHalt is not unsupported. Inherited bodies/streams retain only reused parts; record wrapper narrowing/additions. Bridge is delegated adaptation, never all-vendor parity. Specific unknown questions retain owner; identity uncertainty blocks completeness.

Foundations: OpenAIChat, AnthropicMessages, Gemini, BedrockConverse, MistralChat, OpenResponses. Chat wrappers Alibaba/Groq/MiniMax/Moonshot/OpenRouter/ZAI: body additions and independently reused/wrapped OpenAIChat streams. Messages wrappers Alibaba/Meta/ZAI: body changes/Anthropic inheritance. Responses wrappers Alibaba/Meta/OpenAI/xAI: OpenResponses adapter and wrapper step/terminal behavior. Vertex body variants/OpenAI checkpoint preserve IDs. Compatible routes reuse fixed parents end-to-end. Core ai-sdk bridge is not an exported native protocol object.

Root /home/btnt51/ai/opencode; pinned source prefix rust/target/v2-baseline/.
Source closeout specs/rust-m0r1-provider-media-closeout-qualification.json SHA d2f277e09be03312bc96501164fb92b88801b0dd237c2a48a418879f3cf4548f; actualtask M0.31.r06 accepted2. Capabilities specs/rust-m0r1-provider-media-capabilities-qualification.json SHA ec20c04b862b5161576d4a69567308701e42172c1210e80f5cc46f42746928f2. Historical parent counts are not current; use current accepted authority counts. 870source declarations do not establish wire N.

packages/ai/package.json SHA633910d1b27c05b7ce9b36e4a705b63e90d5e5d3611f9b28c09458ca8fc8ddf3
packages/ai/src/protocols/index.ts SHAfd63d7f402ff4f0936074821c864eb025a02006c9ffa4aaaef3dd81887a5c41a
packages/ai/src/protocols.ts SHA8ab86c2f7ba00c43ab6ab180cd910ce2256d06ade1fb4d5dfceb4ee860d74644
packages/ai/src/route/protocol.ts SHA2f24537445592e16cf0b3ba5477800a6976565235a898b2ed33746e264d7b04c
packages/core/src/aisdk.ts SHA2e49bd2f11260954ba9e1a63a4f80cc2cbfb04ac04bc85f98a5bed4de2c3e527

Provider implementations under packages/ai/src/providers/:
groq.ts SHAd39c700c47b094fe6393dbd01449c61d8d732c7ddf5447abb21f24b52eab93ee
minimax.ts SHA5ac1a971bfc0f6798b129f857614da3ad7eed25aa11af4541a4b7cf0131fa43b
moonshot.ts SHA13494fcd5dccbd194b1cd928f3169a84a689f3b22d49c980e7ea7262ea5753d5
openrouter.ts SHA2fd116a68efe4561c16bba9095361c702f201de5a0e06fc8413c8e439ddd3906
google-vertex.ts SHAc537b34106d8d7498bbd3ccf18fa66a689ca2668586e03915befd8ebd2a5c533
google-vertex-messages.ts SHA0279dad72dac213d4951c14a01d3b8f33c9dc343a9bc91c6a84eccfa940e974f (actual implementation, not google-vertex/messages.ts wrapper).

packages/ai/src/protocols/utils/responses-checkpoint.ts SHA47760d975301a41c4b524c67b419bf7d8a59bdfff27f287832e088076479dd7b
packages/ai/src/route/transport/http.ts SHA6046f567e525cae87bd9aadda2b2117d016e8693543466a12ea92216e96c5d5b
packages/ai/src/route/transport/websocket.ts SHAd6ba6b5960bac617c2e0302b50f305e809d17d21ec2eb99bba119b600ef0c56a
packages/ai/src/route/transport/websocket-channel.ts SHA9c4e8ad4f8f5578b71a7950b2606c33994963250a6ec081f7503a1996101de32

No exactM0.33.r01 budget/alias or proposedartifact/test all-ref history found inanalystprep; coordinator independentlycheckedempty beforewriters. No generic sourcecrawler/capture infrastructure/Originalimports. Publichelperandtestsownedtesteronly. Supplement v2a willsettle precise auxiliary scope and oracle ordering beforewriters.


Supplementv2a source anchors: accepted67protocol-relatedkeys from specs/evidence/rust-m0r1-ai-subpath-reconciliation/catalog1.json SHA bbee51f4980c5b2936d78e8ac5eee3cc0caab6c43695236c4ad2744e3e65e9a6; allother197keys/257roots remainM031-owned. Provider/media IDs43/23 from specs/evidence/rust-m0r1-provider-media-capabilities/mappings5.json SHA8e53b237dc3e1db56fe8d0e16c597fbdbdba8ed013756acfd3beaebe27704165. Exposuremeta from exposures5.json SHAef2eedc1839c71bf1c612611df15a2bb40b28468de278f79f915ec6c78c64063. Each selectedkey maps toprimary/auxiliary scopes; no canonicalID perutility. Sourceorderingsemantic withinfacts; allstatement/ref/blocks collections uniqueunordered.
