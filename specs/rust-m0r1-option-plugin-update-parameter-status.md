# M0.29 — аргумент plugin update target

Принято на попытке **2/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-plugin-update-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-plugin-update-parameters/public-validation2.json),
[ревью CLEAR](evidence/rust-m0r1-option-plugin-update-parameters/review2.json).

Новых запусков Original нет. Оmitted/missing — разные IDs с argv[plugin,update],
обе используют один фактический G04: обновляются все eligible package plugins
в его settled Git fixture. Resolved source revision842e59aa…→3419ffc…,
server.js digest меняется, package.json/version остаётся1.0.0. Stdout Updated
Server plugin "fixture.remote.git"+LF,stderrпуст,exit0. Valid configuredPluginTarget
m0r1-remote-plugin@^1.0.0 использует другой R04 registry fixture: installed/package
1.0.0→1.1.0, меняются package.json и server.js. Stdout Updated Server plugin
"fixture.remote.registry"+LF,stderrпуст,exit0. R/G fixture epochs не смешаны.

Заявленные installed files сверены с ожидаемыми байтами accepted oracle, а не
только с номером версии/exit0. Конфигурация и sentinel files сохранены, unrelated
marker не изменился. Target-window endpoint requests привязаны к соответствующим
capture IDs. Поздние marker/inventory snapshots включают отдельные reload/readback
операции; это не inference активации из stdout, не exhaustive client-read/syscall
trace и не global filesystem/network guarantee.

Пустая строка остаётся suppliedtarget. В выбранном R04 fixture нет empty target:
после inventory acquisition exact matching даёт noitems, stdoutпуст, логический
stderr «Error: Plugin is not configured: »,exit1. Per-package update calls и
update renderer не достигаются; service/network/filesystem preparation возможны.
Это К с related фактическим K04-02 update unknown-target, не новый empty capture.
Raw producer unproven сохранён под принятым v14 outer adjudication; stack private.

R07/G07 HTTP503 status-check failure остаётся наблюдением No plugin updates
available+LF/exit0 при неизменных configuration/sentinel/markers/installed данных.
Это не успешная замена. Разные inventory readback operation IDs — identitymetadata,
не изменение данных. Cold/settled check observations оставлены только как
свидетельство prerequisites, не выданы за новый cold-update прогон/исправление.
Historical owned cleanup26mandatoryactors/70processchecks/1180paths принят
в прежнем scope; sampling nonexhaustive, нового OS audit нет.

Попытка1 остановилась на ошибке metadata checker: сравнивала readback IDs как
состояние. До public/projection writes и без Original calls. Попытка2 сравнивает
четыре категории данных отдельно от identities; contract и исходные результаты
не изменены. Failedattempt1 сохранена; бюджет не сброшен, осталось12попыток.

Ровно1запись: **954→955 принято / 15→14 открыто / всего969**.
Остаток M0.29 — **11 параметров / 39 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen inventory76/250, прежние бюджеты/акты и M4 сохранены.
Далее **M0.29.r04.serve-hostname-parameters** —1hostname/3варианта/4входа,
затем прочие serve/uninstall/upgrade параметры, два профиля и полнота M0.29.
Порядок M0→M2→M3→M4 сохраняется.
