# Public AI API reference for rotation v4

For both v4 briefs. Classification and rotation follow the v4 tester brief; the old blanket stop after QuotaExceeded is superseded.

```ts
import { AIError } from "@opencode/ai"

if (error instanceof AIError) {
  const reason = error.reason
  // Public reason fields: _tag, message:string, body?:string,
  // http?: { status:number, url:string, headers:Record<string,string> }.
}
```

FreeTierError is not an exported SDK class. Feed public tag/message/body/status into the v4 classifier before flattening. Model-local and unknown-scope quota may advance to another free model; known global/authentication/free-tier restrictions stop. Do not inspect private causes or emit full bodies, headers or stacks. Other failures follow v4 status semantics.

Public stream events: text-delta has id and text:string; tool-call has id, name:string and input:unknown; finish is the terminal event. No tool is executed by this runner.

The public catalog is `{object:"list",data:[...]}`. Each chat model advertises its native URL at `model.api["chat-completions"].base_url`, not a top-level model base_url. Prices are `model.cost.text.input.price`, `model.cost.text.output.price` and optional input.cache entries.

Cancellation may settle by either normal iterator termination or rejection after the locally requested abort; no particular abort error shape is required. Record first text/local-abort time and elapsed consumption settlement, enforce the five-second bound, and do not classify a timely expected abort as a failed provider request. Access/quota restrictions retain priority. Abort from the 45-second deadline is not cancellation success. Timers/races must be cleared and an unfinished iterator closed before starting another request.

Default make()/OpenAI-compatible performs no automatic retries or model fallback. Consume each iterable once; do not recreate failed calls. Budget counts consumed SDK inference executions, not catalog GETs or underlying HTTP redirects. Use the current advertised native endpoint to avoid relying on legacy redirects. Default transport redirect behavior is not independently qualified.
