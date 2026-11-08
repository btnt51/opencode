# M0E public assertion clarification v1.6

M0E01–07, supplementspublicv1.5/normativev1.1 unchanged.10cases34clauses,
20Rustexecute/14blocked,existingCLI/75s/fourlanes/ownership/deps/commands.
Planfirst. No productionreads/introspection. normalized is anyvalidJSON:null,
bool,string,integer,finitefraction,array,object. Observationnull meansabsent;
observation{normalized:null,...} valid. No inventednormalizedkeys.
HTTPadmission{data:item}; list{data:[items...]}; itemid/sessionID/type/payload/
delivery/time.created. Nativecorrelatedreplyresult listsitemID/text/delivery;
history.messages empty is nativeinvisibility; baselinebothfiltereddata arrays
empty. C02metadata{tag:first,nested:{n:1}},C03metadataexactly{tag:first}.
C04/C05originalID/session/type/payload/delivery unchanged; destinationempty where
applicable. C06A/B/Cqueue thenA/Cunchanged afterrepeat/missing noops. C09 prove
admissionackidentity plusreopenedID/text/queue andinvisibility. Otherliteral
expectations/IDs unchanged. Ack+poststate mayprovesemantics; no fixedreadcounts.
C10follow=false; initial/reopen mayafter=0 consistently,exclusiveafterobservedN.
No weakeningrequired enqueue. Logresponse.body.text originalSSE,framesparsed;
frame.data eventJSON. Durable{id,type,data,durable:{aggregateID,seq,version}};
enqueueidentifiesSession/inbox/item; sync{type:log.synced,aggregateID,seq}.
Validate ordering/onesync per correspondingresponse, notcumulative acrossreads.
Exclusive equals initialevents>cursor plusvalidmarker, reopen sameinitialcursor.
M0E01/06 errorsbegin error: CATEGORY:. Failedclausesmayhavenonnullreasons;
requireoperationalreasons. Rust-onlyallowsbaselineverificationlifecycle but no
baselineSessionadmissions. SupportedRustmismatchfails honestly, notblocked/pass.
Add publiccoverage for operationalfailure retainingcompleted/other-targetevidence,
continuinglatercases; cleanupfailure failsrunwithoutrewritingcompletedcounts;
no-reportfailurespreserveoutput. Usecoordinatorpublicfailurefixtures asneeded;
no sourcechanges/faultCLIflags. Keepdedicatedtestownership/M0Binvocationonly.
