# M0.29 — параметр serve port

Принято на попытке **1/14**: **1 параметр / 3 варианта / 6 входов / 30 измерений**.
[Акт](rust-m0r1-option-serve-port-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-serve-port-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-serve-port-parameters/review1.json).

Foreground без порта ищет от4096, повышая номер только после EADDRINUSE; service
config port в этих входах не участвует. В единственном новом omitted-запуске
собственный guard держал127.0.0.1:4096,4097 предварительно проверен свободным;
проба закрыта до запуска. Target AF_INET127.0.0.1:4097/PID32 подтвердил readiness
credentialed health200. Stdout server listening on http://127.0.0.1:4097+LF,
stderr пустой; один SIGINT => ordinary130/signalnull/reaped, без timeout/fallback.
Startup~9.195s и SIGINT→completion~0.172s укладываются в90s/10s границы.

Separate --port 0 буквально совпадает с принятым M0.14 foreground argv. Inline
--port=0 использует К эквивалентности parser + related принятое наблюдение;
повторных запусков нет. Explicit0 сохраняется и напрямую выбирает ephemeral port,
а не поиск от4096. Принятый URL/health/PID/exit130/bootstrap/cleanup сохранены
в историческом scope без нового глобального OS аудита.

--port=1 парсер допускает и передаёт в direct bind. В изолированном capture
среда отказала: stdout пуст, native ServeError с причиной
«Error: permission denied 127.0.0.1:1», naturalexit1/signalnull/reaped, без health
или shutdown actions. Это результат данной среды, не универсальный запрет port1.
--port=-1 также допускается парсером; native ServeError с причиной
«RangeError: The value of "options.port" is out of range. It must be >= 0 and
<= 65535. Received -1», naturalexit1/signalnull/reaped. Это downstream failure,
не parser rejection. Stack-bearing stderr769/831bytes остаётся приватным;
публичны sanitized diagnostic и rawhash/length, не полное буквальное тело.

--port=1.5 отвергается integer parser до handler: servehelpstdout, stderr указывает
invalid --port, значение1.5 и integer requirement,exit1. Это К закреплённого
парсера/renderer с related accepted invalid-port output, не новый literal capture
и не глобальная гарантия отсутствия подготовки/network/filesystem эффектов.

Всего3новых target и9проверенных supporting CLI. Каждая actual namespace preflight
доказывает отличные user/mount/PID/net IDs,onlyloopback/noexternalroute,closedprobe.
Все3 rawcapture_complete=true/wrapper0/observer0. Bootstrap unchanged; descriptors
закрыты; процессы reaped; inner/outerroots удалены. Каждый outside observer:
7из7 наблюдавшихся generations nonrunning, sampling nonexhaustive.

Sampling PermissionErrors7/4/4 сохранены с неизвестной причиной. Omitted7 возникают
после SIGINT и validemptysocketsample. В обоих native-failure capture первые ошибки
возникают до parentterminalobservation; их нельзя называть ошибками после exit.
Независимая TCPtable проверена после reap: только guard4096 для omitted; пусто для
1/-1. Exacttimestamp отсутствует: доказана фаза/порядок с completionrecords.
Guard закрыт отдельно и4096rebindprobe закрыта. Это отсутствие retained listener
в проверенной фазе, не утверждение «listener никогда не существовал».

Ровно1запись: **956→957 принято / 13→12 открыто / всего969**.
Остаток M0.29 — **9 параметров / 33 варианта и 2 профиля**. M0 — **28/65**,
родитель partial. Frozeninventory76/250, hostname, старые акты/бюджеты и M4 сохранены.
Далее **M0.29.r04.serve-cors-parameters** —1cors/4варианта/7входов, затем прочие
serve/uninstall/upgrade параметры, два профиля и completeness M0.29.
Порядок M0→M2→M3→M4 сохраняется.
