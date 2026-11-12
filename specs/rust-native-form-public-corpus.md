# M4.07.b finite public corpus v1.0.4

FORM01–06;14 groups only. Every literal definition, submitted answer and expected
outcome must be in manifest BEFORE operations; generated actual IDs are correlated.
No expected output is read from implementation or observed response. Root owns
Original comparison and HTTP group14. Native paths are owned synthetic fixtures.

## Fixed questions

Groups01/02:

```json
{"questions":[{"question":"Choose color","header":"Color","options":[{"label":"Blue","description":"Cool"}]},{"question":"Choose features","header":"Features","multiple":true,"options":[{"label":"Fast","description":"Speed"},{"label":"Small","description":"Size"}]}]}
```

Groups04–08 use:

```json
{"questions":[{"question":"Continue?","header":"Decision","options":[{"label":"Yes","description":"Proceed"}]}]}
```

## Fourteen groups

1. Two questions, answer {q0:"Other",q1:["Fast","Small"]}. Exact projection,
   output/metadata/content from contract; no result/second provider request before
   answer; two requests and FORM_DONE afterward.
2. Same questions, answer {}. Answers [[],[]], both text Unanswered.
3. Empty questions {questions:[]} and malformed option
   {questions:[{question:"Q",header:"H",options:[{label:1,description:"D"}]}]}.
   Native recoverable INVALID_ARGUMENTS, sanitized content message Invalid question
   arguments; no form; fresh NEXT_DONE. Original rejection class compared rather
   than platform/schema diagnostic wording.
4. Permission question/* ask precedes form. Once exposes form, reply {q0:"Yes"}.
   Separate Session rule denies question/*; question is absent from advertised tools.
   A forced call returns recoverable TOOL_UNAVAILABLE with canonical tool.execution
   content (v1.0.3), no form/request; ordinary FORM_DONE then fresh NEXT_DONE. Observe distinct pending stages; no save patterns.
5. Dismiss waiting question. Cancelled detail, pending lists empty, stale settlement409,
   no ordinary completion/continuation; fresh NEXT_DONE carries exact dismissed payload.
6. Interrupt waiting question. One cancellation transition, no ordinary continuation;
   fresh request works with exact interrupted history payload.
7. Close waiting question. Natural close/reap, no fallback. Restart SAME DB shows
   no old forms. Record observed shutdown outcome; do not ask a closed process for detail.
8. Two active Sessions wait independently. Answer one and cancel other, no cross-settle.
9. Generic six-type fixture below: typed valid answer, exact retained answer, no default/
   hidden injection, external acknowledged. Generic forms independent of permission config.
10. Invalid definitions below: no creation/event; correct classification/message.
11. Invalid answers below remain pending; then valid correction. Closed/custom options,
    item bounds, duplicate selections and large integral binary64 included.
12. Conditional fixture below: eq/neq, membership, AND, unanswered/inactive cascades.
13. String scalar fixtures below: formats, JS-only/invalid regexp, leap date, UTF-16.
14. Root HTTP/SSE: id frm_owned_http, title HTTP, fields [{key:"x",type:"string",required:true}].
    Duplicate409, missing/wrong owner404, {} invalid400/Missing required form field: x,
    {x:"ok"} reply204, terminal get answered, repeated reply/cancel409, lists exclude it;
    auth401 before lookup, event correlation, complete error bodies retained. Also
    independent generic form cancellation must not interrupt unrelated tool Session.

Settled detail remains10min from settlement; pending no TTL. Actual restart removes
all forms. Retain all available terminal observations independently of assertion outcome.

## Typed fixture and invalid answers (groups09/11)

```json
{"title":"Typed form","fields":[{"key":"name","type":"string","required":true,"hidden":true,"default":"AB","minLength":2,"maxLength":4,"pattern":"^[A-Z]+$"},{"key":"ratio","type":"number","minimum":0.5,"maximum":1.5},{"key":"count","type":"integer","minimum":1,"maximum":3},{"key":"enabled","type":"boolean","required":true},{"key":"tags","type":"multiselect","required":true,"options":[{"value":"alpha","label":"Alpha"},{"value":"beta","label":"Beta"}],"minItems":1,"maxItems":2,"default":["alpha"]},{"key":"ack","type":"external","url":"https://example.invalid/owned-form"}]}
```

Valid answer:

```json
{"name":"AB","ratio":0.5,"count":3,"enabled":false,"tags":["alpha","alpha"],"ack":true}
```

No URL is opened/fetched. Change only indicated value:

| Change | Exact INVALID_ANSWER message |
| --- | --- |
| omit name | Missing required form field: name |
| name:A | Form field is too short: name |
| name:ABCDE | Form field is too long: name |
| name:ab | Form field does not match pattern: name |
| ratio:"1" | Expected number for form field: ratio |
| ratio:0.4 | Form field is too small: ratio |
| ratio:1.6 | Form field is too large: ratio |
| count:1.5 | Expected integer for form field: count |
| enabled:"false" | Expected boolean for form field: enabled |
| tags:"alpha" | Expected string array for form field: tags |
| tags:[] | Missing required form field: tags |
| tags:[alpha,beta,alpha] | Too many selections for form field: tags |
| tags:[other] | Invalid option for form field: tags |
| omit ack or ack:false | External form field must be acknowledged: ack |
| extra:true | Unknown form field: extra |

Additional small forms in group11: closed string choice with option A rejects B
(Invalid option for form field: choice); custom:true permits B. Multiselect tags
minItems:2 rejects one selection (Too few selections for form field: tags).
Unbounded integer 100000000000000000000 succeeds.

## Invalid definitions (group10)

| Definition | Exact INVALID_FORM message |
| --- | --- |
| duplicate x,x | Duplicate form field key: x |
| b references later/self/missing a | Form field condition must reference an earlier field: b -> a |
| b references preceding external a | Form field condition must reference an earlier field: b -> a |
| boolean a, value yes string | Form field condition value must be a boolean: b -> a |
| number/integer a, string condition | Form field condition value must be a number: b -> a |
| string/multiselect a, numeric condition | Form field condition value must be a string: b -> a |
| closed option A referenced with B | Form field condition value must be one of the field's options: b -> a |

HTTP400 InvalidRequestError field fields, exact above message. For self-reference
use b referencing b and substitute b -> b; earlier-field rule otherwise unchanged.

## Conditions (group12)

```json
[{"key":"gate","type":"boolean"},{"key":"tags","type":"multiselect","options":[{"value":"A","label":"A"}]},{"key":"detail","type":"string","required":true,"when":[{"key":"gate","op":"eq","value":true},{"key":"tags","op":"eq","value":"A"}]},{"key":"other","type":"string","required":true,"when":[{"key":"gate","op":"neq","value":true}]},{"key":"cascade","type":"string","required":true,"when":[{"key":"detail","op":"neq","value":"x"}]}]
```

{} succeeds. {gate:false} misses required other; adding other:ok succeeds.
{gate:true,tags:[A],detail:x} succeeds, cascade inactive. detail:y misses cascade;
adding cascade:ok succeeds. Supplying inactive detail fails
Form field is not active: detail. Unanswered references make BOTH eq/neq false.

## Scalar formats (group13)

One-field x forms. Invalid answer first, valid correction settles:

| Field | Invalid / valid | Exact INVALID_ANSWER message |
| --- | --- | --- |
| string format email | a@b / a@b.test | Expected email for form field: x |
| string format uri | relative/path / https://example.invalid/a | Expected URI for form field: x |
| string format date | 2023-02-29 / 2024-02-29 | Expected date for form field: x |
| string format date-time | not-a-date / 2024-02-29T12:00:00+02:00 | Expected date-time for form field: x |
| string pattern (?<=A)B | AC / xABy | Form field does not match pattern: x |
| string pattern [ | any string | Form field has invalid pattern: x |
| string maxLength2 | 🙂a / 🙂 | Form field is too long: x |

Invalid-pattern form creation succeeds; invalid answer leaves pending, then cancel.
Do not weaken to a Rust-only regexp subset or count Unicode scalars instead of UTF-16.


Amendment v1.0.2 (same FORM01–06/14groups): group02 content exactly:
```text
User has answered your questions: "Choose color"="Unanswered", "Choose features"="Unanswered". You can now continue with the user's answers in mind.
```
Execution-time gate rejection (not group04 whole-tool deny) uses this compact JSON STRING:
```json
{"error":{"type":"permission.rejected","message":"Permission denied: question"},"content":[]}
```
Interruption of a waiting question retains canonical durable/future content:
```json
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```
Native structured codes/status remain separate. Permission events are the documented
permission.asked and permission.replied; no permission.rejected event is required.
Match current call identity, preserve no-form/noordinarycontinuation/lifecycle checks.
No ownership or scope change.


## Amendment v1.0.3 — configured whole-tool deny (FORM01/03/06, group04)

For the question profile, evaluate agent rules followed by Session rules on each
model request. Take the last rule whose action matches question. If its resource
is literal "*" and effect deny, omit question from advertised tools. Saved grants
do not restore availability. Other tool policies and M4.07.a gates are unchanged.

A provider that nevertheless calls the hidden question receives this recoverable,
correlated result; it does not enter permission or Form waiting:

```json
{
  "isError": true,
  "output": {
    "type": "error",
    "code": "TOOL_UNAVAILABLE",
    "message": "No tool named \"question\" is currently available. Please use a tool from the available tool list."
  },
  "content": "{\"error\":{\"type\":\"tool.execution\",\"message\":\"No tool named \\\"question\\\" is currently available. Please use a tool from the available tool list.\"},\"content\":[]}"
}
```

Persist/project the exact compact content string, including in the second provider
request. Ordinary continuation completes FORM_DONE. A fresh same-Session request
returns NEXT_DONE and retains the earlier tool payload. No form, permission request
or saved choice is created. Ask profiles continue to advertise question and require
permission→once→Form. Actual execution-time rejection remains permission.rejected;
that is not the whole-action deny oracle. Compare actual advertising, forced-call
recovery and future model content on Original. All14 groups and ownership remain.


## Test-operation clarification v1.0.4 (FORM01–06 unchanged)

Ordinary Session replies (create/prompt/history) have a15s limit. Form/permission
controls retain strict2s. Settlement polling uses one absolute15s deadline from the
relevant admission/decision acknowledgment; each history request receives that
remaining deadline, without a separate2s cap. Nonterminal replies may be polled
again within the same budget. Never restart the15s window after a running reply.
Persist each reply before further polling; preserve available failure/partial data.
Running is neither terminal success nor failure. No production change follows from
this operation correction. Run affected group04, then full required Form suite;
permission control timeouts remain separate unresolved checks. No new group/scope.
