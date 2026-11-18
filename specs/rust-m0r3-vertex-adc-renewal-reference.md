# Vertex ADC renewal qualification

K: один public auth удерживает lazy GoogleAuth client promise; каждый apply получает
access token. SDK10.5.0 обновляет отсутствующий/expiring cache, default eager threshold
300000ms; положительный expires_in задаёт expiry_date. Explicit project исключает
ненужный discovery. Source hashes и связанные initial-only observations закреплены.

Недостающий N: реальное истечение первого токена и последующая замена через тот же
publicauth, немедленный cached третий apply. Original4 PASS: реальная пауза1102ms после первогоapply; token1/2/2, STS1/2/2. Один retained publicauth;1freshchild,2ownedHTTP,scope1ms/refusal15ms,outer3.882s. Child0/reaped/rootremoved, errorsnull. Readiness/strict/parse4 PASS7.775s; canonical4 PASS4.088s. Historicalattempt4 pendingreview; preserved withlatercorrections.

Root renewal N будет связан с общим helper K для трёх дочерних Vertex facade, не
с literal crossproduct. Failure/retry/concurrency, cloud/model/platform/performance
не принимаются. Explicit/custom/Express caller ownership и13других familyIDs сохраняются.

Current runtime8: same3apply/token1-2-2/request1-2-2, realwait1102ms, operation1364ms, actualdisposal2ms/orderedaftercachedcomplete, awaitedreceiverstop/TCPrefusal12ms, child0/reaped/rootabsent/outer3.384s. Strict/parse/readiness8 PASS7.721s; canonical8 PASS4.254s. Runtime4/7 andtheirunsuccessfulattemptoutcomes preserved; total3executions ofONEcase. No broaderclaims. PublicQA8 PASS, affectedreview8 CLEAR/40refs+4fixturehashes, format8 PASS. Acceptedattempt8/14.
