# Public tester supplement v1b — CL01–CL06

Same contract. Authority.accepted accepts only JSON true in oracle and candidate;
false violates its literal schema. Schema violations require exit1, persisted FAIL,
all six check records and CL06 failure; unaccepted authority remains rejected by CL01.
Preserve the existing negative assertion. Actual21discovered methods must allpass.
Reuse frozen oracle1/candidate1 unchanged by hash; new CLI report is validation2.
Canonical provenance remains separate. No new Original execution or added security scope.
