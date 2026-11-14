# M0.29 — параметр serve hostname

Принято на попытке **2/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-serve-hostname-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-serve-hostname-parameters/public-validation2.json),
[ревью CLEAR](evidence/rust-m0r1-option-serve-hostname-parameters/review2.json).

Без hostname foreground выбирает127.0.0.1, не читает service hostname config;
explicit127.0.0.1 даёт тот же выбор. Это К с принятым M0.14 наблюдением явного
loopback: его argv ставит hostname перед port, текущий frozen input — после.
Эквивалентность независимых flags обоснована исходниками; literal capture текущих
omitted/valid входов не заявлен. Port0 сохраняет прямой ephemeral bind без scan.
Terminal --hostname без значения отвергается парсером до serve handler: help в
stdout, логическая диагностика «Missing value for flag --hostname. Expected: string»
в stderr, exit1. Это К парсера/renderer и related принятое help-наблюдение, не новый
прогон и не глобальная гарантия отсутствия preparation/network effects.

Пустая строка — отдельный supplied hostname, не default. Единственный точный
Original запуск serve --port0 --hostname"" выполнен в попытке1 с реальными
частными user/mount/PID/net namespaces, loopback-only и закрытым preflight probe.
Наблюдение: kernel AF_INET6 ::, port33543; CLI stdout
server listening on http://0.0.0.0:33543+LF, пустой stderr; credentialed health200,
matching namespace PID30, healthURL http://[::]:33543. Оба loopback endpoints
подключились. Это три разных представления адреса, а port — значение этого запуска.

После readiness один SIGINT: ordinary exit130, signalnull, reaped, без timeout
или fallback. Startup/HTTP/shutdown уложились в90s/10s/10s границы. Bootstrap digest
до/после совпал; оба post-stop probes получили ConnectionRefusedError, inner и
outer fixture roots удалены. Внешний observer связал hostPID/NSpid/start/netns;
7из7 наблюдавшихся поколений nonrunning. Sampling не исчерпывающий, гарантия относится
к этому Linux fixture, не к любой платформе.

Попытка1 завершилась неуспешно: после успешного runtime и cleanup общий collector
провалил строгую metadata assertion. Исходные capture_complete:false, wrapperexit1
и четыре PermissionError сохранены в hash-bound private archive. Слушающий сокет
записан до SIGINT, отсутствие сокета — после SIGINT и раньше всех четырёх ошибок.
Точный syscall/причина ошибок неизвестны; их нельзя приписывать выходу процесса.
Попытка2 — отдельный фазовый разбор уже записанных фактов и проверки, без нового
Original запуска. Разбор подтверждает обязательные native факты отдельно от
неуспешного aggregate capture, который не переписан в PASS. Всего1target+3supportCLI;
в попытке2 —0запусков. Failedattempt1 и единый бюджет сохранены, осталось12попыток.

Ровно1запись: **955→956 принято / 14→13 открыто / всего969**.
Остаток M0.29 — **10 параметров / 36 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial; Frozen inventory76/250, старые акты, бюджеты и M4 сохранены.
Далее **M0.29.r04.serve-port-parameters** —1port/3варианта/6входов, затем прочие
serve/uninstall/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется.
