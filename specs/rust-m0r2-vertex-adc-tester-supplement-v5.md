# Public operation supplement v5

ADC01–06 и16cases/9requests oracleнеизменны. Послеreserve6 correctionscomplete,
затемgatesтолькопокомандеcoordinator.

## Network proof

Не предполагать,чтокомандабезfamilyflagвозвращаеттолькоIPv4. Раздельныеoutputs:
```text
ip -j -4 route show table all
ip -j -6 route show table all
```
Альтернатива: определятьactualfamily каждогоparsed destination ивыбиратьегоallowedrange.
СохраняютсятолькоUPlo,IPv4 127.0.0.0/8,IPv6 ::1/128,всеroutesdevlo,
default/прочиеdestinationsзапрещены. Loopbackbroadcast разрешён.

## Evidence до assertions

ActualnamespaceIDs ирезультатnamespacevalidation сохраняются. Послеподтверждения
изоляцииactualJSON link/address/IPv4routes/IPv6routes пишутсядоnetworkassertions.
Наотказеrawdata,конкретныйoffendingrecord,stage/verdict; частичныеданныетожесохранять,
не заменятьоднимобщимсообщением.

Coordinator делаетpreflightвновыхprivate namespacesдоnative. IPv4-onlyloopback
допустим,посколькувсеADCendpoints127.0.0.1; еслинужнанастройкаIPv6,толькоownnetns,
before/aftersnapshots,тежеassertions. Hostnetworkне менять.

Firstfailedgate STOP; никакогоruntimefallback/ослабленияassertions/повтораtarget5.
NativechildrenтолькопослеактуальногоPASSisolation/network. Firstfailure/cleanupотдельно.
