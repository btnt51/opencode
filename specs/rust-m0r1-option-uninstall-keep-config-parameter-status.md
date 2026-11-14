# M0.29 — uninstall keepConfig

Принято на попытке **2/14**: **1 параметр / 4 варианта / 6 входов / 30 измерений**.
[Акт](rust-m0r1-option-uninstall-keep-config-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-uninstall-keep-config-parameters/public-validation2.json),
[ревью CLEAR](evidence/rust-m0r1-option-uninstall-keep-config-parameters/review2.json).

Новых запусков Original нет. Документы baseline, определения CLI, закреплённый
парсер и обработчик устанавливают К: omitted/inline false/negation → false;
bare flag и alias -c → true. Valid и true имеют одинаковые argv, разные frozen IDs.
Во всех входах force=true, keepData=false, dryRun=false: без подтверждения,
с реальным удалением. KeepConfig управляет только Config; Data, Cache, State и
остановка owned service не сохраняются этим флагом.

Повторно использован финальный принятый M0.22, compiled curl/Linux A9.8.7.
C05 буквально исполнял uninstall --force и удалял все четыре appdirs. False и
negated связаны с ним через К эквивалентности синтаксиса. C04 исполнял оба keep
флага и сохранял Config **и Data**. Для true/valid/alias сохранение Config берётся
из C04, удаление Data — из C05; независимость ветвей подтверждена К. Совместный
true-only исход производный, отдельный буквальный запуск не заявлен.
Сохранение Session из C04 не переносится на входы с keepData=false.

Fixture соответствует C05-before: изолированные appdirs, owned copied executable,
живой owned service, уже очищенный shell PATH, без sibling binary. False stdout —
принятый нормализованный C05 oracle. True template производный: Config `(keeping)`,
без блока Removed Config, с Removed Data. Shell PATH строка C04 не переносится.
Expected text отделён от реальных length/digest witnesses. Все соответствующие
наблюдения завершились naturally 0/signal null/reaped, stderr пуст, без timeout.

Для true ожидается сохранность Config directory/marker/opencode.json, остальные
три appdirs удалены. Для false удалены все четыре. Actual before/after arrays
сняты до следующего CLI. Owned PID nonrunning/listener closed, binary regular/
executable/mode/reported digest witness и unrelated sentinel сохранены.
Curl binary удаляется вручную: printed rm не выполнялся. Nested private-string
witnesses не объявляются восстановленными байтами/файловым digest. Наблюдение
ограничено известными owned процессами и этим fixture, без общей OS-гарантии.

Ровно одна запись: **960→961 принято / 9→8 открыто / всего 969**.
Остаток M0.29 — **5 параметров / 19 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen76/250,193 parent statuses,738 instructions, предыдущие
бюджеты/акты и незавершённая M4 сохранены. Использовано2/14, осталось12попыток. Попытка1 завершилась FAIL из-за лишнего
условия validation operator; source evidence1 не переписан и не объявлен новым запуском.
Далее **M0.29.r04.uninstall-keep-data-parameters** —1keepData/4варианта/6входов,
затем оставшиеся uninstall/upgrade параметры, два профиля и полнота M0.29.
Порядок M0→M2→M3→M4 сохраняется.
