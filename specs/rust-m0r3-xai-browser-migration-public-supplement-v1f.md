# Public operational supplement v1f — XM01–06 unchanged

Exitsemantics: mainreturn0 -> process0; ordinaryfixturefailure ->1; accepteddispatch
143/130 propagateUNCHANGED. Validboundary:
```python
try:
    code = main()
except Exception:
    # Persist/report existing sanitized ordinary failure.
    raise SystemExit(1)
raise SystemExit(code)
```
NEVERcatch BaseException aroundfinalexit orcollectSystemExitfromdispatch asordinaryerror.
Ifcaughtforfinalization re-raiseSAMEexit. Alwaysjoinwatchers/persistoutputs BEFOREdispatch.
Requiredknownrootcleanup guaranteed evenifdispatchexits; retaincleanupdiagnosticsseparately,
neverreplacepending143/130 by1. No normalvalidation/furtherdispatchaftersignalexit.
Strict3actualPASS reuseonlyidenticaltypedinputhashes/explicitorigin. Currentreadiness
mustbindcorrectedlauncher andactualcheckCLIexit0; readiness3aloneisnotCLIacceptance.
AllXMrequirements/onecase/twographs/oracle/deadlines unchanged. No new runtime/Original/
genericprobe suite. Existingdefaultcheck mayrebuildcurrentreadiness withoutnewCLIflags.
