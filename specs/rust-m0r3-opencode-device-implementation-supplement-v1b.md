# Implementation supplement v1b — operational contract

OC01–06/sixcases21requests unchanged. Coordinatorcomputes overallmonotonicdeadline
beforeunshare andsuppliesOC_OVERALL_DEADLINE parentonly; runrequiresit, checkdoesnot.
Childenvunchanged. Native=min(now270,overall),call=min(start56.25,native,overall).
Readinessuses strictN.public.json sanitizedmetadata, validatesoriginfullreceiptbytehash
withoutparsingprivatediagnostics; no customJSONlexer.
Publicactiveconnectioniscredential/env/undefined(noimplicit). Projectactivecredential
ornull; failurecases no storedcredential/no credentialconnection, notabsenceallconnections.
Cancelafterterminalreturnsvoidsuccess; recordonceforOC01/03/04/05, unallocatedOC02/06.
No storedcredentialremoval/extraHTTP implied. No production/helper edits/newexecution.
