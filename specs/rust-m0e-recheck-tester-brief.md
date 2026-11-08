# M0E public response tester clarification v1.5

M0E01–07, supplementspublicv1.4/normativev1.1 unchanged. All10cases34clauses;
20Rustexecute/14blocked. No newflags/fields/deadlines/assertions. Coordinator
resumes edits explicitly. PublicCLI/environment/ownership/commands unchanged.
M0E01/02/06/07 provenance/benchmark/CLI/report/atomicity/cleanup/limits retained.

M0E03–05 public response mapping:
Baseline HTTP JSON {data:...}. Prompt/synthetic200 item{id,sessionID,type,payload,
delivery,time.created}. Userpayload{text,metadata?}; synthetic adds description?.
InboxGET200 {data:[items...]} ordered. DELETE/PATCH204 empty. Conflicts409.
FilteredmessageGET200 {data:[...],cursor:{...}}; invisible means both data empty.
Rustready {event:ready,protocol:m2a/2}; unique requestid/op/fields. Replies
{id,ok:true,result:...} or {id,ok:false,error:{code,...}}. Prompt/enqueue result
sessionID/itemID. Inboxlist ordered [{itemID,text,delivery}]; successfulcancel/
update null. History exposes inbox/messages; no visibleinputs means messages[].
Preserve actual nativeerrorcodes.
SSE durable JSON{id,type,data,durable:{aggregateID,seq,version}}. Enqueue type
session.inbox.enqueued, data.sessionID/inboxID/item. Sync{type:log.synced,
aggregateID,seq}, integerwatermark (C10nonempty). Retain originalSSE andframes.

normalized is arbitraryJSON. Resolve observation.raw_operation_indexes via
operation.index; check matchingcase/target, requestidentity/payload/rawreply.
Combine before/after supporting operations. Never demand invented normalizedkeys.
Literal expectations:
C01text/identity: first survivesreplacement, acksameoriginalID,onepending.
C02metadata/delivery/text: {tag:first,nested:{n:1}},queue,firsttext retained.
C03text/description/metadata/delivery/identity: first,first description,
{tag:first},queue,uniqueoriginalID retained.
C04user/synthetic: crosssessionconflict,originalunchanged,otherinboxempty.
C05user-synthetic/synthetic-user: crosstypeconflict,originalunique/unchanged.
C06order/middle/repeat/missing: A/B/C thenA/C; repeatedB/neveradmittedD cancels
succeed with no furtherchanges.
C07default/queue/pending/invisible: steer,queue,admissionorder,bothfilteredempty.
C08delivery/identity/payload/order: requeue givesbothqueue/sameIDs/texts/A-Border.
C09graceful/sigkill/invisible: ackID/text/queue surviveeachreopen,no visibleinputs.
C10enqueued/ordered/synced/exclusive/reopen: matchingenqueue,increasingnonnegative
sequences,onevalidsync,exactgreatercursor,stableevents/IDs/sequences/watermark.
No productiondiagnosis is part of this brief. No normalized-shape addition.
