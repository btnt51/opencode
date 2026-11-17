# Public inventory contract — SK01–SK06

Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
37namespaces (IDs provider:<namespace>):
```text
Alibaba Anthropic AnthropicCompatible AssemblyAI Azure Baseten BlackForestLabs
Cartesia Cerebras CloudflareAIGateway CloudflareWorkersAI DeepInfra DeepSeek
Deepgram ElevenLabs Fal Fireworks Google Groq Meta MiniMax Mistral Moonshot
OpenAI OpenAICompatible OpenAICompatibleResponses OpenCodeZen OpenRouter Replicate
Runway Stability TogetherAI TypeSafeAI VercelAIGateway XAI ZAI ZAICodingPlan
```
Declared IDs remain as accepted: Moonshot→moonshotai, OpenCodeZen→opencode,
OpenAICompatible and OpenAICompatibleResponses→openai-compatible.
Exclusions: provider:AmazonBedrock, provider:AmazonBedrockMantle, provider:GoogleVertex,
provider:GoogleVertexChat, provider:GoogleVertexMessages, provider:GoogleVertexResponses.

All family suffixes below have prefix M0.32.r03.:
```text
shared-key-env
provider-azure.azure-cli
provider-digitalocean.browser
provider-github-copilot.device
provider-gitlab.pkce
provider-opencode.device
provider-openai.chatgpt-browser
provider-openai.chatgpt-headless
provider-poe.browser
provider-snowflake-cortex.browser
provider-xai.device
provider-xai.browser-credential-migration
native-vertex.adc-renewal
native-bedrock.credential-rotation
```
Only shared-key-env is this_leaf; others retained_obligation. Scope inventory is not
acceptance. Core Azure/OpenAI/XAI OAuth obligations are distinct from native homonyms.

inventory-v1.json:
```text
schemaVersion:1,task:M0.32.r03.shared-key-env,baseline,
authorities:[{id,path,sha256,accepted:true,scope}],
nativeRows:[{id,namespace,declaredID,defaultManagedOAuth:source_not_applicable,
 authFacetRefs:[{authorityID,path,sha256,pointer}],
 limitFacetRefs:[{authorityID,path,sha256,pointer}],
 directReuse:[{caseID,classification:literal|composed,scope}]}][37],
excludedNativeIDs:string[6],coreReuse:[{authorityID,caseID,kind:N,scope}],
callerAuthLimit:string,familyRoster:[{id,scope,disposition:this_leaf|retained_obligation}][14],
newOriginalRuns:0,newRuntimeTests:0,whole_r03_accepted:false,
whole_M032_accepted:false,whole_epic_accepted:false
```
Empty directReuse is permitted if nothing pertinent is claimed. Do not invent case
coverage. IDs/pointers/hashes and DIRECT mappings compare against frozen accepted
public projections; do not read production source or canonical private proof.

Public QA inputs under specs/evidence/rust-m0r3-shared-key-env/:
inventory-v1.json, accepted-profile-projection1.json, accepted-core-projection1.json.
accepted-authority-projection1.json supplies exact expected authority metadata.
Reference: specs/rust-m0r3-shared-key-env-reference.md. Qualification pending QA/review
may state accepted:false. Hash each reviewed artifact and report six SK findings.
No new runtime tests or Original execution. Broader counts remain M0 30/65,
parents43/58/92, CLI968/1/969. Authority/document case scopes stay bounded; I07 is
command-method standalone persistence, not a literal standalone key login.
