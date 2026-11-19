# Form create and recipient state implementation brief v1.0

FRM01–06, M0.41.r01, 1-050. M0.38.r01–r04 accepted. Use pinned OpenCode 2.0.16 on owned native loopback.

Create API exposes optional id, title, optional metadata, nonempty fields. The owning session and its location determine the recipient; there is no separate recipient property. Record six schema variants as source contract. Create owned sessions A and B in directory one and C in directory two. Create a fixed form under A and an auto-ID form under B. Require HTTP200 and exact Info, owner detail pending, correct owner list, B/C cross-owner detail 404, empty session C, and correct location-wide membership. Capture two exact volatile form.created events with owner info. Start observer before mutations.

Close observation and server scope by EOF. Require exit0, reap, listener refusal and actual outer root cleanup. Retain native input/output receipts, source anchors, independent tests and review. Answer, validation of answers, cancellation, disappearance, restart and provider behavior retain separate scopes.

## FRM05 operation supplement v1.1

After successful stdin EOF, exit0 and reap, the former listener probe must report OSError with errno ECONNREFUSED. Other socket failures do not establish connection refusal. The public owner detail route, Form operations, timeout and all other criteria remain as stated above.
