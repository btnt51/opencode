# M0.29 — uninstall keepData

Принято на **1/14**: **1 параметр / 4 варианта / 6 входов / 30 измерений**.
[Акт](rust-m0r1-option-uninstall-keep-data-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-uninstall-keep-data-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-uninstall-keep-data-parameters/review1.json).

Документы версии, CLI и закреплённый parser устанавливают defaultfalse, alias -d,
baretrue/inlinefalse/negationfalse. Valid и true — разные ID с одинаковыми argv.
keepConfig=false,dryRun=false,force=true. Force исключает confirmation; keepData
сохраняет Data независимо от Config, не отменяет Cache/State removal и shutdown.

Без новых Original-запусков используются принятые M0.22 C04/C05 через общий
[historical-public](evidence/rust-m0r1-option-uninstall-keep-config-parameters/historical-public1.json),
без копирования снимков. C05 uninstall --force — literal omitted и all4dirs removal;
false/negated связаны К эквивалентности. C04 имел оба keep flags: сохранял Data
и Config, удалял Cache/State. True-only Data retention + Config deletion —
производный совместный исход К независимых ветвей и соответствующих Н, не новый
буквальный запуск. Fixture C05-before: compiled A9.8.7/curl/Linux, owned live service,
очищенный shell PATH, без sibling binary. Ожидаемый true stdout производный из C05:
Data `(keeping)`, без RemovedData, с RemovedConfig, без C04 ShellPATH строки.

Data directory/marker retention подтверждается снимками; равенство полного
публичного Session export после исторического C04 restart — отдельно двумя
accepted M0.22 audit facts. Это не побайтовое равенство всего Data tree/DB и не
новый restart frozen true-only argv. False удаляет все4appdirs; true сохраняет
Data и удаляет Config/Cache/State. Accepted natural0/nullsignal/reaped, stderr
пустой, no timeout. Owned PID nonrunning/listener closed; binary executable,
mode/reported digest witness и sentinel сохранены. Printed manual rm не исполнялся.
Typed witnesses не восстанавливаются в raw строки/байты; before/after сняты до
следующего CLI. Наблюдения ограничены прежним fixture и известными owned процессами.

Ровно1запись: **961→962 принято / 8→7 открыто / всего969**.
M0.29: **4 параметра / 15 вариантов и2профиля**; M0 **28/65**, родитель partial.
Frozen76/250,193parents,738guidance,прежние бюджеты/акты и M4 сохранены.
Далее **M0.29.r04.uninstall-dry-run-parameters** —1dryRun/3варианта/5входов,
затем force/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется. Это Original reference, не Rust-паритет.
