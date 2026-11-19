# Public Form recipient test v1.0

FRM01–06. Return a plan before coding. Own only rust/e2e/tests/form-recipient/. Coordinator runs the approved CLI in a closed loopback namespace. Use public HTTP, controlled paths and synthetic credentials only.

POST /api/session with location.directory creates A/B in directory one and C in directory two. Require200/data.id. Open authenticated GET /api/event before form creation, expect text/event-stream and first server.connected. POST /api/session/<A>/form with {"id":"frm_recipient_a","title":"Synthetic recipient form","metadata":{"purpose":"M0.41.r01"},"fields":[{"key":"name","type":"string","required":true}]}; require200 and exact data Info plus owner sessionID. POST the supplied second shape under B with no id; require200 and generated frm_ ID. Info has no state.

GET owner detail adds exactly state {"status":"pending"}. Owner lists have each exact Info and owner only. A-form detail under B and C returns404. C list is empty. GET /api/form with URL-encoded location[directory] returns both forms for directory one and no forms for directory two. Compare members by ID. Require two form.created payloads with data.form exact Info; ignore valid unrelated frames. Then close SSE, server stdin EOF, exit0/reap/listener refusal, root cleanup via coordinator receipt. No reply/cancellation operation.

## FRM05 operation supplement v1.1

After successful stdin EOF, exit0 and reap, the former listener probe must report OSError with errno ECONNREFUSED. Other socket failures do not establish connection refusal. The public owner detail route, Form operations, timeout and all other criteria remain as stated above.
