# M0.29 — параметр serve service

Принято на попытке **2/14** (evidence/publicchecks из попытки1): **1 параметр / 3 варианта / 5 входов / 25 измерений**.
[Акт](rust-m0r1-option-serve-service-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-serve-service-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-serve-service-parameters/review1.json).

Новых запусков Original нет. Omitted,false--service=false,negated--no-service
выбирают explicitbooleanfalse/stdiofalse/mode default. Bare--service выбирает
true/stdiofalse/mode service; valid/true — один argv с разными frozen IDs.
Canonicalnegation — синтаксис парсера, не объявленный alias. Конфликтов соstdio нет.

Omitted буквально совпадает с accepted M0.14 foreground. False/negated используют
К parsing/mode equivalence и related foreground Н. True использует К независимого
flag-order equivalence и actual accepted service Н: исторический argv ставил
--service раньше hostname/port; новый literal capture не заявлен.

Всеstdouttemplate server listening on http://127.0.0.1:ALLOCATED_PORT+LF,
stderr пустой. Foreground credentialedhealth200/ownPID,oneSIGINT=>ordinary130/
signalnull/reaped,послеservice statusstopped. В service fixture actualPID882050,
URLhttp://127.0.0.1:45485,runningstatusURL+LF; public service stop exit0/empty
streams, launched serveexit130/signalnull/reaped, afterstatusstopped+LF.
Service process actions[]: прямой foreground SIGINT не перенесён на public stop.
Service остаётся выполняющимся сервером до shutdown, не completed daemonlauncher.
Конкурентные выборы/чужой incumbent не квалифицированы этими входами.

Service меняет cwd наglobalhome, читает managedconfiguration/configured synthetic
password при удалённых environment credential overrides. CLIhostname127/explicit0
имеют nullish precedence надconfig;0сохраняется какephemeral. Foreground service
config не наследует и использует syntheticenvironmentcredential. Correctconfigured
credential200,missing/wrong401/emptybody/Basicrealm"Secure Area". PID/port относятся
к старому fixture; secretvalues не опубликованы. Password preparation/URL-PID-id
registration меняют private service storage, его неизменность не утверждается.

Opaque accepted streams/body сохранены typed length/digest witnesses; ожидаемый
текст выделен отдельно и сверён с witness, raw recovery не заявлен. Safehealth
PID/URL связаны с actualbodywitness. Bootstrap hashes before/after совпадают
для всего accepted пятислучайного fixture, не новых per-input snapshots. Owned
listeners unreachable,процессы reaped; accepted outsideobserver3из3observedgenerations
nonrunning/rootabsent в прежнем nonexhaustive scope, без нового OS audit.

Ровно1запись: **958→959 принято / 11→10 открыто / всего969**.
Остаток M0.29 — **7 параметров / 26 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen76/250,193parentstatuses,738guidance,CORS4budget/history,
hostname/port/M4 сохранены. Попытка1 failed при подготовке integrationchecker; её candidate/publicPASS/review1 сохранены. Проекция применена один раз; попытка2 только завершает integration/finalization без повторной promotion/Originalcalls. Принято на2/14, осталось12попыток.
Далее **M0.29.r04.serve-stdio-parameters** —1stdio/3варианта/5входов, затем
uninstall/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется.
