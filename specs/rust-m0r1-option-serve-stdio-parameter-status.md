# M0.29 — параметр serve stdio

Принято на попытке **1/14**: **1 параметр / 3 варианта / 5 входов / 25 измерений**.
[Акт](rust-m0r1-option-serve-stdio-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-serve-stdio-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-serve-stdio-parameters/review1.json).

Новых запусков Original нет. Omitted, --stdio=false и --no-stdio выбирают false /
service=false / default. Bare --stdio выбирает true / service=false / stdio;
valid и true — одинаковые argv с разными frozen IDs. Negation поддерживается
закреплённым парсером и не является объявленным alias. Конфликта режимов нет.

Omitted буквально совпадает с accepted M0.14 foreground. False/negated используют
К syntax/mode equivalence и related foreground Н. True использует related stdio Н
и К независимого порядка flags плюс удаления дополнительных CORS: старый argv
содержал ранний --stdio и два custom origins, frozen — поздний --stdio без CORS.
No-Origin health/auth не меняют CORS-ветвь. Старые custom-origin ACAO headers не
перенесены на эти входы; literal changed argv capture не заявлен.

True stdout — compact JSON {"url":"http://127.0.0.1:ALLOCATED_PORT"}+LF,
stderr пустой. В accepted fixture PID882003/URLhttp://127.0.0.1:37583, stdout33bytes
с SHA2a08d6141715000d6b45e87e10c345e1e250011f875b4b468811a0b5e0620e41. После
credentialed health200 с ownPID отправлен stdin_eof: ordinary exit0/signalnull/
reaped, без timeout/fallback. False stdout — listening line+LF, stderr пустой;
один SIGINT после readiness даёт ordinary130/signalnull/reaped. Actions, streams
и exit между режимами не смешаны; service stop/registration не требуются.

Явные hostname127.0.0.1/port0 сохранены, порт ephemeral. Ни один режим не читает
service config/incumbent. Используется synthetic environment credential; stdio
читает его до удаления двух password env keys. Удаление — К по source, не новое
наблюдение среды будущих инструментов. Generated-password profile исключён.
Correct credential200, missing/wrong401/empty body/Basic realm "Secure Area".

Opaque accepted stream/body witnesses сохранены как length/digest, expected JSON/
text выделен отдельно и сверён с witness; raw recovery не заявлен. Bootstrap
hashes совпадают для всего accepted пятислучайного fixture, не новых per-input
snapshots. Owned listeners unreachable, процессы reaped; accepted observer3из3
наблюдавшихся generations nonrunning/rootabsent в прежнем nonexhaustive scope.

Ровно1запись: **959→960 принято / 10→9 открыто / всего969**.
Остаток M0.29 — **6 параметров / 23 варианта и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen76/250,193parentstatuses,738guidance,service2/source1,
CORS4/остальные бюджеты/история/M4 сохранены. Принято на1/14, осталось13попыток.
Далее **M0.29.r04.uninstall-keep-config-parameters** —1keepConfig/4варианта/6входов,
затем остальные uninstall/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется.
