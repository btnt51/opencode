# Tool-fragment output boundary — public tester brief v1.0

FRAG01–03, M3B/M3D publicbehavior retained. Planfirst,no productionreads/
introspection/privatefindings. Actualnativeagent+localHTTP/SSE+publicJSONL:
correlatedsession.create/session.prompt/session.history,events/replies/history.
FRAG01 firstHTTP200 SSEchoicesindex0: delta.tool_calls[{index:0,function:
{arguments:'{"text":"x"}'}}],finish_reasonnull,NOcallID/name; thenevent:error
JSON{error:{message:server busy,code:503}}. Secondresponsevalidsuccess. Expect
oneschedulePROVIDER_PROTOCOL,attempt2sameStep1,completed,historylastExecution
steps1/physicalAttempts2,exactly2requests. Onlyrootuser+successassistant inhistory;
no failedempty-ID/namecall,tool,synthetic/executionfromunidentifiedfragments.
FRAG02 recognizedcall-incomplete/echo/argumentsstring{"text":. Completed
finish_reasontool_calls+[DONE] marker=>failedTOOL_FAILED execution/settledperiod,
historyuser/assistant/tool withmatchingID/name/contentTOOL_FAILED,assistant
finisherror/errorTOOL_FAILED;1request/step/attempt,noexecution/retry/synthetic.
EOFnullfinish/noDONE thencontinuedtext=>completed/succeededperiod,2requests,
1step/2attempts; historyuser/failedassistantPROVIDER_PROTOCOL/linkedTOOL_FAILED/
syntheticuser/distinctsuccessassistantcontinued; schedule step1attempt2retryAttempt2;
noexecutionofincompletecall. FRAG03 retainedretry/plugin/cancel/limitsremain.
Preferretainedtestsunchanged; additionalonlyrust/e2e/test_fragment_retry.py and
ownedfixtures. Rootsuppliesbuild/Bun/host, builds/runs; no installs/builds/
realproviders/frozenartifactchanges. Focusedselectors namedM3Bargumentcase and
M3Dincompletecompleted/EOFcases. Reportactualartifact/results/sanitizedfailures.
