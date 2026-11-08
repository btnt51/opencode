# M3D runtime correction — public tester brief v1.1

Existing M3D02/03/04/07/08; paired v1.5/publicschedulev1.3 unchanged. Own ONLY
rust/e2e/test_m3d_recovery.py; plan first, no production/introspection/SQL/fixture
edits/externalcalls. Use publicJSONL/events, settledhistory and loopbackrequests.

1. 503→partialEOF→success: requests3, completed, steps1/physicalAttempts3.
   Exactly2retry.scheduled: steps[1,1], attempts[2,3], retryAttempts[2,3],
   modes[retry,continue]. Preserve failedpartial/synthetic/distinctsuccessIDs.
   Correct the ACTUAL assertion in this method; verify on-diskline before/after.
2. Completedmalformedecho: recognizedcall-incomplete/echo/args {"text": inside
   validSSE choiceindex0, finish_reason tool_calls/DONE/close. One request,
   execution.failed TOOL_FAILED, failedsettledperiod, steps1/physicalAttempts1.
   History user/failedassistant/linkedtool. Assistantfinish:error/errorTOOL_FAILED;
   resultnameecho/matchingtool_call_id/contentTOOL_FAILED. NoJS, tool.completed,
   retry, synthetic or2ndrequest.
3. ActualEOF: samecall/args, finish_reasonnull/noDONE/close, secondresponse
   successfultext. Two requests, completed successfulperiod, steps1/attempts2.
   Oneschedule step1/attempt2/retryAttempt2/modecontinue/codePROVIDER_PROTOCOL.
   History user/failedassistant/linkedTOOL_FAILED/synthetic/distinctsuccessful
   assistant; failurecodePROVIDER_PROTOCOL. Nextrequest hascall/result/exact
   existingcontinuationtext in order. NoJS or tool.completed forcall-incomplete.
4. Approvedphysicalrecovery unchanged opaque/config/endpoint: completedoriginal
   rootitemID, steps2, absentphysicalAttempts, onenewrequest. Already passed;
   preserve it, no need further edits unless verification requires.

Retain returned matching terminal AND execution.period.settled frames; assert
terminal fields there, then fetchsettledhistory before counts/absence checks.
An unmatched backlog is NOT complete transcript. If collectingrawtranscript,
include eachreceivedframeonce. Never infer terminal fromlastgenericexecution.*
because settlementalso executionevent. Keep strict no-completion assertion.

Rootsupplies absoluteRUST_BIN/BUN/BRIDGE_HOST andactualruns fromrust/: affected4
then PYTHONPATH=e2e python3 -m unittest -v test_m3d_recovery. Boundedwaits; root
must approveany delegatedfocusedrun. Reportpublicfailures/hash/exit/duration.
Publicbriefcontainsnoprivatereports, productionpaths or implementationdiagnosis.
