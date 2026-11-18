# Public operational supplement v1e — XM01–06 unchanged

Use named namespace imports for exported type positions:
```ts
import { Effect, Layer } from "effect"
import { Credential } from "@opencode/core/credential"
import type { ServerOptions } from "@opencode/server/options"
```
Dynamicdestructured namespacevalues cannot serve Effect.Effect/Credential.Info types.
No competingdeclarations. Other value-only heavyimports maystaydynamic afterownedsetup.
Parent alreadyestablishes ownedenv/directories BEFOREchildimports; create/writechild
config BEFOREconstructing applicationLayers.

Constructors requireexplicitdiscriminants forEVERYseed:
```ts
Credential.OAuth.make({
 type:"oauth",methodID:Integration.MethodID.make("browser"),access:"LEGACY_A_ACCESS",
 refresh:"LEGACY_A_REFRESH",expires:1234567890000,
 metadata:{marker:"A",nested:{keep:true},items:["x","y"]},
})
Credential.Key.make({type:"key",key:"MIG_KEY",
 configuration:{account:"OWNED_ACCOUNT"},metadata:{marker:"KEY"}})
```
AllotherOAuthseeds type:"oauth" too. Publictypes:
```ts
type SeedInput = {name:string; input:Parameters<Credential.Interface["create"]>[0]}
type ActiveCredential = {type:"credential";id:Credential.ID;label:string;method:"key"|"oauth"}
const seeds: {name:string;record:Credential.Info}[] = []
let beforeActivation: Credential.Info[] = []
let afterActivation: Credential.Info[] = []
let afterReopen: Credential.Info[] = []
const observation:{activeAfterActivation:ActiveCredential|null}={activeAfterActivation:null}
```
Assignobservationproperty insidegenerator; AFTERscopedsettlement readproperty/handle
null explicitly BEFOREID/method assertions; keyControlassertion unchanged.
DeclareLocationref ONCE. Markerfinalizers Effect.Effect<void>, fullyprovidedvoidgraphs
Effect.Effect<void,unknown> compatible. No genericgenerator-returnannotations/unsafe
assertions/any. Strictbeforelatergates, no oracle/executionscope change.
