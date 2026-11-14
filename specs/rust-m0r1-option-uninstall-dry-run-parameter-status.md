# M0.29 — uninstall dryRun

Принято на **2/14**, исходные наблюдения попытки1:
**1 параметр / 3 варианта / 5 входов / 25 измерений**.
[Акт](rust-m0r1-option-uninstall-dry-run-parameter-qualification.json),
[публичная проверка содержимого PASS1](evidence/rust-m0r1-option-uninstall-dry-run-parameters/public-validation1.json),
[проверка provenance PASS2](evidence/rust-m0r1-option-uninstall-dry-run-parameters/public-validation2.json),
[ревью CLEAR](evidence/rust-m0r1-option-uninstall-dry-run-parameters/review2.json).

Документы baseline/CLI/pinned parser дают defaultfalse/noaliases, baretrue,
inlinefalse/negationfalse. Valid/true имеют одинаковые argv и разные frozenIDs.
Во всех входах force=true,keepData=false,keepConfig=false. DryRun печатает план,
warning/Done и возвращается до confirmation/service/filesystem/shell removal;
поэтому добавление force к историческому C01 не меняет ветвь.

Принятый M0.22 finalrun: C01 uninstall --dry-run завершил CLI natural0/nullsignal/
reaped,stderr пустой,без timeout,~0.387s. Его authenticated service identity после
команды совпала с readiness PID1140658: сервис остался работать. Published
before/after arrays равны для appdirs/markers/config/bashrc/binary/sentinel.
Это не утверждение равенства всех Data-tree/DB байтов, отсутствия любых фоновых
записей или нового Session/restart. Printed Stop background service line — план.

True frozen argv добавляет force: это К эквивалентности + related C01 Н, а не
буквальный новый capture. C01-before содержит ShellPATH entry; его нормализованный
stdout содержит ShellPATHline и Dry run - no changes made, без removal progress.
False fixture C05-before уже с очищенным PATH. Omitted буквально совпал с C05
uninstall --force; explicitfalse/negation — К syntax+C05 Н: все4appdirs удалены,
owned PID nonrunning/listener closed. Output и snapshots двух стадий не смешиваются.
C02 refusal1 и C03 cancellation относятся к другим argv/interaction.

Область: owned compiled A9.8.7/curl/Linux, без sibling binary. Binary и sentinel
сохранены, manual rm не исполнялся. Existing C05 projection используется напрямую;
добавлена только missing source-free C01 projection. Typed length/digest witnesses
не восстановлены в raw строки/байты; expectednormalizedtext отделён от observed.
Новых Original/apps/tests запусков нет.

Попытка1 failed на coordinator mechanical check: archive member ошибочно проверялся
как live file. Ошибка и pre-failure snapshots сохранены. На попытке2 исправлена
проверка ссылок и повторена проверка provenance; source evidence1 не переписан.

Ровно1запись: **962→963 принято / 7→6 открыто / всего969**.
M0.29: **3 параметра / 12 вариантов и2профиля**; M0 **28/65**, partial.
Frozen76/250,193parents,738guidance,прочие бюджеты/акты и M4 сохранены.
Далее **M0.29.r04.uninstall-force-parameters** —1force/4варианта/6входов,
затем upgrade target/method, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4. Это Original reference, не Rust parity.
