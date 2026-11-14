# Empty hostname finite runtime — public tester supplement v1.2

Task M0.29.r04.serve-hostname-parameters,HOSTP03/HOSTR01–03.
This supplement authorizes notesterexecution/edits; awaitoutcomeclarification.

- **HOSTR01:** Exactlyone newtarget serve--port0--hostname"" inownedisolatedfixture,
  initializedbootstrap/syntheticenvcredential. Setup/preflightseparate. Helper
  aloneisolatesenv/tempfiles, notOSnet/PIDns. Actualprivate user/mount/PID/net
  namespacepreflightmustshowdifferentIDs,onlyloopback,noexternalroute; failure
  meansnotargetlaunch. No other hostnameinputs replayed.
- **HOSTR02:** Suppliedhostnamestaysempty,streamsseparate,actualexit/signal/
  timeout/invocation. Announcementdoesnotprovescope: requirekernel socket
  address/family/port andprocessidentity inactualnetns. Ifsuccess,authenticated
  readinessmatchinghealthidentity; no credentials. One90sstartupdeadlinefromlaunch,
  perHTTP<=10sandremaining; readinessfollowedbyoneSIGINT/10snormalwait plusrecorded
  boundedfallbacks. Nativefailureonlyifactualfailure, nottimeout/malformedannounce/
  captureerror. No loopback/wildcard/failuretext/exitpresumed.
- **HOSTR03:** Capturedbootstrapdigestsunchanged,closedlistener,removedownedroot,
  reaping; outsideobservationsbindhostPID/NSpid/start/netns andnonrunningstates.
  NotexhaustiveOScoverage. Paths/hash/time/PIDsmetadataonly, nofollowprivate/source
  files. No syntheticpassword/Auth/privatepayloadinspection.

Clarificationv1.2 correctshelperisolationclaim, keeps prior input/timing/outcome/
cleanup requirements. No Originaltarget yetrun. Qualificationdoesnotaccept
command/profile/Rust/fullM0. Finalreviewandacceptancereceiptstillmandatory.
