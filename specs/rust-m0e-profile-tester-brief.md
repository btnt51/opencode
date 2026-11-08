# M0E declared replay profile — public tester brief v1.8

StableM0E01–07,normativepubliccontractv1.2 supersedesv1.1 onlyprofile/provenance
clarification. Existingpublicv1.7fixtures/scope/interfaces/ownershipunchanged.
Planaffectededitsfirst. No productionreads/introspection/install/sourcechanges/
providercalls. C01–C09baselineusesdefault events.persist omitted. C10baselineuses
public events:{persist:true} BEFORESessioncreate/admit andsameonallreopens with
sameisolateddurablestate. Inspectbaseline start/reopen operation.request.options
actualsanitizedconstructoroptions: C10true,defaultsomit. No newcorpusflags/topfields.
Defaultprofilemayexposewatermarkwithoutretainedpayload, not replayqualification.
C10unchangedclauses: enqueuedactualSession/item/usertext/queue; increasinginteger
nonnegativesequences(gapslegal); onesync perresponse withmatchingaggregate/integer
watermarkcoveringlastseq; exclusiveafterobservedN exactlyinitialevents>N+marker;
matchinginitial/reopencursors stableevents/IDs/sequences/watermark. after0 allowed.
Markeronlyneversatisfiesenqueued. Preservebody.text originalSSE+body.framesparsed;
normalizedanyJSON. Fullbaseline34execute; Rust20execute14blocked includingall5C10
UNSUPPORTED_SESSION_LOG. Existingplatformexception/failures/cleanup/publication
retained. Rootsuppliesartifacts/runs, reportonlyactualpublicevidence.
