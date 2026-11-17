# Public operation supplement v4

ADC01–06 и16cases/9requests oracle неизменны. После reserve5 менять толькоownlauncher.

Из own testdirectory установленнымBun выполнить own-input parse:
```bash
/home/btnt51/.bun/bin/bun -e 'new Bun.Transpiler({loader:"ts"}).transformSync(await Bun.file("runner.ts").text())'
```
Bun здесьruntimeAPI JS-команды -e, не globalvalue вtypedrunner.
Команда преобразует толькоowninput, не исполняетimports/код. Не заменять её
typechecker --noCheck/--noResolve. Strict active-runner typecheck остаётся отдельнымgate.

Длякаждогоreadinessstage в results/attempt5/ сохранить:
- stdout/stderr непосредственно враздельныефайлы;
- actualexitcode либоtimeoutcategory;
- SHA256 точных runner.ts/launcher.py;
- stage/verdictmanifest.

Сначала сохранить, затем вернутьfailure. Не удалять parserstderr инеподменятьего
общим сообщением. Own-input standalone diagnostics можно читать/передаватьcoordinator;
productiondiagnostics не включать. Reuse runtime толькоcompletepassingmanifest с
matchinghashes. Failed/incomplete evidence не переиспользовать/перезаписывать/повторять.

Закончитьcorrection исообщитьcoordinator доgate. Один --check --attempt5 поего
команде; --run послеподтверждённыхreadiness/isolation. FirstfailedgateSTOP,no retry;
firstfailure/cleanup отдельно.
