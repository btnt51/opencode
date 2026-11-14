# M0.29 — параметр serve CORS

Принято на попытке **4/14**: **1 параметр / 4 варианта / 7 входов / 35 измерений**.
[Акт](rust-m0r1-option-serve-cors-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-serve-cors-parameters/public-validation4.json),
[ревью CLEAR](evidence/rust-m0r1-option-serve-cors-parameters/review4.json).

Новых запусков Original нет. O=http://127.0.0.1:50991 уже разрешён default prefix
policy; добавление или повтор O не расширяет доступ. Omitted/count0 декодируются
в[], forwarding undefined; valid/count1 —[O],count2 —[O,O]. Порядок/дубликаты
сохраняются; trim, URL normalization/validation отсутствуют. Min0, максимум не
объявлен: искусственная ошибка верхней cardinality не добавлялась. Foreground
не наследует service CORS config. В artifacts undefined/массив имеют явный kind.

Omitted/count0 буквально совпадают с принятым M0.14 foreground: ephemeral loopback
listening URL+LF,stderr пустой,authenticated health200/ownPID,одинSIGINT=>ordinary130/
signalnull,reap/listenerclosure/bootstrappreservation в прежнем scope. Valid/count1/
count2 имеют К точного forwarding/predicate и related accepted HTTP/lifecycle Н,
не новые literal argv/origin captures. Повторяющиеся argv сохраняют отдельные IDs.

Related M0.14 stdio HTTP: два иных configured origins имеют authenticated GET200
с matchingACAO;OPTIONS204,emptybody,ACAO,authorizationallowheader,max-age86400.
Blocked nondefault origin даёт GET200/OPTIONS204 безACAO; это не HTTP rejection.
Производные ожидания для O помечены К + related Н. Stdio JSONstdout/EOFexit не
перенесены на foreground. Исторические OPTIONS bodies сохранены typed witnesses
length0/emptydigest; derived expected_body привязан тремя pointers, не выдаётся
за наблюдённое/восстановленное тело O или сериализованный witness JSON.

Empty token отвергается NonEmptyString до handler. Использованы accepted
serve--cors= и К эквивалентности supplied-empty форм: helpstdout,логический stderr
«Missing value for flag --cors. Expected: Schema validation failed: Expected a
value with a length of at least 1»,exit1. Terminal--cors даёт другой К parser path:
«Missing value for flag --cors. Expected: string»,helpstdout/exit1/handlerunreached.
RawCLI rowunproven сохранён под accepted outerjudgment. Source rejection не
объявляется новым исчерпывающим наблюдением OS/network/filesystem preservation.

Попытка1 провалила сравнение opaque body witness с буквальной пустой строкой.
Попытка2 ошибочно изменила immutable accepted filename при versioning новых
artifacts. Обе остановились до candidate/projection writes. Попытка3 создала
candidate, но public check потребовал явный undefined и раздельный expected body;
failed snapshots3 сохранены. Analyst root recheck и обе уточнённые briefs сохранены.
Попытка4 проверяет typed fields/pointers/hashes до publication; все три неудачи и
единый бюджет сохранены, осталось10попыток. Actual Original calls во всех циклах0.

Ровно1запись: **957→958 принято / 12→11 открыто / всего969**.
Остаток M0.29 — **8 параметров / 29 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial; frozen76/250,193parentstatuses,hostname/port/бюджеты/M4 сохранены.
Далее **M0.29.r04.serve-service-parameters** —1service/3варианта/5входов, затем
stdio/uninstall/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется.
