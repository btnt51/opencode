# M0.29.b — read-only CLI option semantics

Статус: **принято 23 из 23 записей группы M0.29.b**. Авторский прогон 36 и независимый прогон 37 завершились с результатом 64/64 PASS на одинаковых неизменённых файлах. Ревью 3 — CLEAR. [Финальная приёмка](rust-m0r1-option-readonly-qualification.json) связывает проверки, исходные наблюдения, аудит данных и заключение ревью.

Объём: session/list — 4, models — 2, reload — 2, auth/list — 3, stats — 12 записей; всего 23 записи, 76 вариантов, 127 атомарных условий и 23 перекрёстных ограничения. План из 105 строк выполнен как 96 сохранённых запусков Original и 9 квалифицированных переиспользований. Повторные запуски Original не потребовались. [Implementation brief](rust-m0r1-option-readonly-implementation-brief.md), [public tester brief](rust-m0r1-option-readonly-tester-brief.md), [план наблюдений](rust-m0r1-option-readonly-public-corpus.md).

В матрице **869 принятых и 100 открытых записей из 969**. [Аудит приёмки](evidence/rust-m0r1-option-readonly/promotion-audit-v1.json) подтверждает переход только этих 23 записей и сохранность остальных операций, профилей и истории. Родитель M0.29 остаётся частично выполненным: открыты 97 записей параметров и 2 профиля. M0: **28/65**, осталось 37 пунктов. Полная совместимость Rust этим результатом не заявляется.

Следующий атомарный результат — **M0.29.c: параметры auth и MCP**. Порядок работ: полностью M0, затем M2 → M3 → M4. Остальная текущая работа сохранена.

История подготовки и проверок ниже содержит состояния на момент каждого этапа; прежние счётчики и ожидавшиеся проверки не описывают текущий статус.


Подготовлены exact-byte matrix/parent-ledger snapshots,23rows/76variants и104 prospective recipes. Qualification+archive+member+stream hashes подтверждают4public refused-owner records; inheritedauthv1.5 добавляет auth/list refusal,JSON/conflict/standalone/wrongprimary facts. Исходный legacyreport opaque; неизвестный per-step cwd не выдуман. Исходный statsrecipe6records/2projects извлечён с точным SHA; nonemptyownedAuthfixture из10files hash-verified. Execution/reuse mask и конкретный runtimefixture ещё не frozen; приложений0, никаких parameter acceptance.

Prerequisite audit: exactsnapshot/source/archive/qualifiedstream bindings проверены;9 reuse candidates и5ownerrefusal proofs выделены. Полный план105rows: прежние104+отдельныйdefault-limit probe. Base6records/2projects неизменны,probeдобавляет3recordsдля7models/6tools. Никаких новых targetexecutions/parameteracceptance; nextgate execution/reuse mask+literalruntimefixture freeze.

Admission gate пройден:9accepted_reuse/96execute из105плановых строк. Это классификация reuse, не выполненные новые вызовы. Новых executions0; параметров принято0. Полные literalfixtures/supportschema/outputoracles ещё требуются до runtime/checkerGO.

## Runtime checkpoint: models

Первая группа9/96execute выполнена на immutable Original Source P. [Публичные наблюдения](fixtures/rust-m0r1-option-readonly/models-captures-v1.json), [Root audit](fixtures/rust-m0r1-option-readonly/models-capture-audit-v1.json). Это завершённый capture slice, не acceptance отдельной поставки или параметров. Полный объём105rows/23records/76variants сохранён;9accepted reuse не пересчитываются как новые вызовы.

Проверены: неявный V49376, явный U через proxy49378→49375, отдельный холодный child, пустое/отсутствующее server-значение, конфликт flags, server перед подкомандой и фактический401с неизменённым неправильным Basic. Конфиги/sentinel и каталоги U/V сохранены. Провайдерных запросов0. Независимый observer подтвердил остановку33/33процессов; supervisor cleanup complete. Точные argv, включая пустую строку MO-C05, связаны с успешными execve и PID generation. Observer отдельно помечен как теряющий пустые argv elements; этот факт не скрыт.

Сохранены особенности оригинала: MO-C02 coldstandalone exit0/empty catalog (MODELS06); MO-C08 rejects --server перед подкомандой. Неудачная попытка r1 (ошибка Root readiness URL) сохранена, targetexecutions0, cleanup complete; исправленная r2содержит9targetexecutions. Full raw stderr со stack traces остаётся opaque; публичный projection содержит diagnostic и точные byte/SHA descriptors.

Следующее:87оставшихся execute в группах session/list,reload,auth/list,stats; после полного capture — публичный checker, независимая проверка и reviewer. Тестер пока WAIT GO. До общего gate ни параметры, ни M0.29не закрываются. Порядок M0→M2→M3→M4 неизменен.

## Runtime checkpoint: reload

Выполнены ещё9execute RE-C01…08/CON-RE-401. [Публичные наблюдения](fixtures/rust-m0r1-option-readonly/reload-captures-v1.json), [Root audit](fixtures/rust-m0r1-option-readonly/reload-capture-audit-v1.json). Успешные implicit/standalone/explicit вызовы вернули `Configuration reloaded\n`; explicit Uproxy содержит GET `/api/info`200 и POST `/api/location/reload`204. Wrong password дал фактический401. Все target результаты сохранены без подмены поведения до-child/empty/missing/conflict flags. После **каждого** target заново проверены direct U/V info и восстановление исходного трёхмодельного каталога, с прежними PID/URL. Fixed inputs не менялись, providerrequests0. Supervisor cleanup complete, independent33/33nonrunning.

Совокупно18/96новых executions;78ещё требуются. НачатSL17стенд с публично создаваемыми101U/3V/2standaloneсессиями; его pending результаты в эти18не включены. Полный SL canonical readback необходим до принятия capture slice. Public checker/reviewer ещё не запускались, parameteracceptance0, M0:28/65.

## Runtime checkpoint: session list

Выполнены17новых execute SL,3точных reuse по исходному ledger сохранены. [Публичные наблюдения](fixtures/rust-m0r1-option-readonly/sessions-captures-v1.json), [Root audit](fixtures/rust-m0r1-option-readonly/sessions-capture-audit-v1.json). До targets публичный API создал101U/3V/2standaloneсессии. Canonical full exports до/после всей группы полностью совпадают для106сессий, сообщения пусты, inference не выполнялся. Standalone seedserver остановлен до CLI; новый privatechild прочитал свои2сессии; отдельный readbackserver после targets подтвердил сохранность.

Наблюдены default100из101, `-n 1`, явный tableформат100строк, точные numeric/format/empty/missing/conflict diagnostics и actualproxy401. Повтор `--max-count 1 --max-count 2` вернул1сессию: сохранено первое значение. Для standalone выбранный endpoint связан с успешным `getsockname` именно stdio-child; дополнительная попытка подключения к127.0.0.1:1234 сохранена отдельно. Source `core/plugin/provider/lmstudio.ts` определяет этот адрес как built-in discovery; фактический HTTP path не захвачен. Его нельзя выдавать за выбор Session server или модельный inference.

Supervisor cleanup complete; independent51/51nonrunning, ownedprovider34475requests0, fixedfiles/catalogs сохранены. Всего35/96новых targets,61ещё требуются; запущен AU10стенд, pending не включены. Automated public checker/reviewer по всему105rowcorpusещё требуются; acceptance0, M0:28/65.

## Runtime checkpoint: auth list

Выполнены10новых execute AU;3точных AU reuse по исходному ledger не повторялись. [Публичные наблюдения](fixtures/rust-m0r1-option-readonly/auth-list-captures-v1.json), [Root audit](fixtures/rust-m0r1-option-readonly/auth-list-capture-audit-v1.json). Публичный API создал U2/V1/standalone1owned credential connections; до/после сохраняется полный canonical provider object каждого профиля. Публичная projection содержит безопасные id/name/connections и digest полного объекта; helpers/ключи остаются opaque.

Подготовительныеr1/r2провалились с0targets: private wellknownfixture listener49378конфликтовал с целевымproxy. После recheck аналитика сохранено парное уточнениеv1.0.4: только derived fixture listeners U49710/V49711/S49712, target endpoints и105rowcorpus неизменны. Ровно3literal replacements в каждой объявленной server.jsкопии связаны с originalSHA/resultSHA/bytes до приложения. Original fixture не менялась; новые копии не объявлены byte-identical reuse. Standalone seedserver завершён, probe подтвердил свободный49712доtargets, успешныйbind49712привязан к новому stdiochild. Все неудачные попытки/cleanup сохранены.

Observed implicit/standalone/explicit JSON, explicit default text, format rejection, empty/missing/pre-childserver и фактический401с исходным wrongBasic. Дополнительные подключения к127.0.0.1:1234/11434/8000сохранены как отдельные local discovery attempts; Sourceзадаёт эти default origins для LMStudio/Ollama/vLLM. Выбор private API доказан childgetsockname, а не равенством stdout. Inference не выполнялся. Supervisor cleanup complete, independent37/37nonrunning, fixedinputs/canonicalobjects сохранены.

Всего45/96новых targets;51STexecuteещё не выполнялись. После полного capture нужны sharedpublicchecker,negativeguardchecks,archiveaudit иreviewer. Parameteracceptance0, M0:28/65; порядок M0→M2→M3→M4 сохранён.

## Runtime checkpoint: stats / all96captures complete

Выполнены51новыйSTexecute. [Публичные наблюдения](fixtures/rust-m0r1-option-readonly/stats-captures-v1.json), [Root audit](fixtures/rust-m0r1-option-readonly/stats-capture-audit-v1.json). Два genuineownedGitпроекта имеют разныеprojectIDs. КаждыйU/V/standaloneпрофиль получил6публичных импортов с literal message/tool/time/token/costданными из accepted recipe. Полные genuine templateinfo сначала экспортированы и связаны с конкретными payloads до imports; менялись толькоid/title. Пустые helper templates удалены доtargets. Все три canonical6-recordистории сохранены; отдельный Sourceprivatechild прочитал seededusage.

После50STbasecaptures (и завершённых45MO/RE/SL/AUcaptures;9старыхreuseуже qualified) U получил только3объявленныхprobeimports. До них исходные6exports повторно совпали; затемзафиксированы9canonicalrecords до последнего target. ST-LIMIT-DEFAULT-PROBE показал5из7models(z,f,e,d,c; omitteda,b) и5из6tools(zeta,epsilon,delta,alpha,beta; omittedgamma), стоимость42,840tokens,20finished/1unfinishedcalls. Все21полных postsetupexports(U9/V6/S6) совпали с каноническими history snapshots.

Rootарифметика независимо пересчиталаJSONtotals/models/tools/activity и текстовые sections/rows/median/errorrates/calendarcells из публичногоfixture. Range.to связан с actualwallclockbounds; весьrunостался в одномUTCдне. Повторные days/year/limit сохранили observedfirstvalue; emptyprojectaccepted и далemptyJSONrangefrom=to. Все исходные argv/emptystrings/exit/stdout/stderr/HTTPstatus сохраняются. Исходныйstartup r1завершился доsupervisor/Sourceapps (Roottools-pathshadow);0targets, observer1/1nonrunning, failureсохранён. Исправленныйr2выполнил51targets; supervisorcleanupcomplete, independent119/119nonrunning; providerrequests0.

Общий сбор:96selectedcaptures+9exactreuse=105rows. Additional4exactaccepteduses ([bindings](fixtures/rust-m0r1-option-readonly/additional-accepted-uses-v1.json)) покрывают omittedauthformat, omittedsessionformat/default100, statsyear/projectdot иprojectID в ИСХОДНЫХqualifiedfixtures; это0новыхrows/0executions, не prospectiveUclaims. Старые private stream schemas/unknown metadata сохранены; historicstatsopaquecontents не выдаются за заново прочитанный текст.

Парноеschemaуточнениеv1.0.5: [annex](rust-m0r1-option-readonly-aggregate-schema.md). Исторические1.0.3/1.0.4inputs/captures не переименованы. Tester остаётсяWAITGO доfrozenaggregate/oracles/coverage. Параметров принято0; M0:28/65. M0.29родитель/обаprofiles и весьM0не закрыты.

## Frozen aggregate / public checker in progress

Собран [aggregatev1](fixtures/rust-m0r1-option-readonly/aggregate-v1.json):105rowresolutions,96selectedcaptures/9exactreuse,23records/76variants/127evidenceatoms и23crossconstraints. [Literal slices](fixtures/rust-m0r1-option-readonly/literal-slices-v1.json), [oracles](fixtures/rust-m0r1-option-readonly/semantic-oracles-v1.json), [coverage](fixtures/rust-m0r1-option-readonly/variant-coverage-v1.json), [Rootaudit](fixtures/rust-m0r1-option-readonly/aggregate-audit-v1.json), [archiveindex](fixtures/rust-m0r1-option-readonly/archive-index-v1.json), [bindings](fixtures/rust-m0r1-option-readonly/bindings-v1.json).25JSONmemberpublicarchive прошёл allowlist/byte verification; private source/runtime/helper payloads исключены.111primaryprivateRefs Rootverified и opaque. Отдельные streamattestations связаны с фактическими rawbase64bytes; canonicalrows/coverageRef/ownerRefs summary зафиксирован доAggregate/Bindings, безhashcycle. Все rowpointers/Refs/mirrors проверены.

Clean public tester получил толькоbrief/schema/operation-allowlist, вернул обновлённыйplan1.0.5 иGO на единственныйdedicatedtestfile. Writer AST/staticonly, тесты ещё НЕ запускались. Общий `validate_model` обязан сначала принятьpositivebundle, затем отклонитьcoherentlyreboundsemanticnegatives черезожидаемыеguardIDs. Rootне редактируетtestlogic. Все23parameterverdicts покаpartial/pendingchecker+reviewer; this is not acceptance.

Canonical `bun run check` изcontinuationroot реально завершилсяexit0: lint4485files/0warnings/0errors; typecheck35/35successful,35cached(41packagesinscope). Источник результата — toolcompletion session30000; повтор безновогооснованияне требуется. ProductionProtocol/HttpApiне менялись, generateне требуется. M0остаётся28/65, matrix846/969.

## Shared validator actual PASS — reviewer pending

Исправленный AST-only tester file реально выполнен Root из continuation/rust/e2e:30/30PASS,37.806s unittest/38.109swrapper,exit0. [Actual result](evidence/rust-m0r1-option-readonly/public-check-result-v1.json), [actual log](evidence/rust-m0r1-option-readonly/public-check-r5.log), [canonicalBun](evidence/rust-m0r1-option-readonly/canonical-bun-v1.json). TestsourceSHA c3098f5fa05b942c44ddfd33035b66b9e90b1cbad2990e8a260f9a7606830632 связан с тем же frozenbindingsSHA91a2397e06b285edb241ec72001b8277c723fab4c710d4a1dbb436018edfd2ce. Root лишь byte-mirrored проверенныйtestfileC→R; testlogic менял толькоtester.

Всеfailedr1–r4logs/sourcehashes сохранены. После двухfailedcorrectionrounds аналитик перепроверилpubliccontract: exact IDs сcolons иdisposition-specificprovenance. Данные/CLIне перезапускались иfrozenbundleне менялся. r5принялpositiveпервым, затемsharedvalidatorотклонилcoherentlyreboundnegativecopies поintendedguards.

Следующийgate — readonly reviewer пообоимbriefsv1.0.5/clarifications/finaldiff. Пока23parameterverdicts/active969casematrix не повышены, M0:28/65/matrix846accepted123missing. БолееширокийM0.29/обаprofiles/native/wholecommands остаютсяpartial.

## First affected review — CHANGES_REQUIRED

Reviewer проверил именноsourceSHA c3098f5fa05b942c44ddfd33035b66b9e90b1cbad2990e8a260f9a7606830632 иactual30/30PASS, но вернул6P2 к test-owned validator: полные atom/crossconstraint привязки, реальные semantic/rendered outputs, полнота selection proof, независимые preservation/phase baselines, lifecycle/ownership и archive bytes/types/allowlist. Rootartifact defect не подтверждён. Предыдущий30PASS остаётся историческим фактом, не достаточной qualification. Никакие23records не повышены.

Analyst преобразовал review в pairedPUBLICbriefv1.0.6 с observablecounterexamples/intendedguards; rawreviewdiagnosis/linenumbers/privatehelpercontext не передавались cleanTester. OneconsolidatedAST-only correction: revisedplan/public-inputquestions first, Rootapproval thenwriter. Если нужного public baseline/provenanceнет, вопрос передаётся analyst/Rootcuration; privateSources testerне открывает. Приложения/CLI не перезапускаются, frozenv1не переписывается. СледующийactualRootsuite/review толькопослеownerready. CanonicalBun ужеPASS, productionTSне менялся.

Analyst подтвердил final phase-separated qualification: immutable aggregate-v1 со старым partialcapture-verdict остаётся неизменным; новыйfinalacceptance report обязан связать exactv1hash/coverage/oracles/актуальныеchecks/reviewCLEAR, затем разрешено ровно23live rowpromotions. Покаэтоусловныйнеприменённыйcandidate846→869,123→100,total969; M0:28/65, broaderparent/profiles/nativepartial.


## Supplemental independent evidence v1.0.7

На публичные вопросы tester опубликован отдельный [supplement](fixtures/rust-m0r1-option-readonly/public-supplement-v1.json), связанный [operation v2](fixtures/rust-m0r1-option-readonly/public-bundle-operation-v2.json). Исходные aggregate/bindings/archive v1 не изменены. Дополнение содержит 6 фазовых наборов исходных файлов, 14 канонических эталонов, 1581 сохранённую операцию подготовки всех попыток, 315 наблюдавшихся поколений процессов, 147 контрактов запросов и 150 нормативных предикатов (127 atoms + 23 cross constraints). Секретные значения и содержимое приватных файлов заменены дескрипторами; неизвестные точные wait/parent факты обозначены явно.

Root перепроверил хеши сохранённых исходных файлов, соответствие обоих снимков всех 96 запусков независимым эталонам, ожидаемые U HTTP-запросы и точные привязки 127 atoms. Это аудит опубликованных доказательств, не итоговая приёмка checker. Paired v1.0.7 сохранён; уточнённый plan одобрен, clean tester получил GO только на свой testfile, AST-only. Новых приложений/CLI не запускалось. Canonical Bun уже PASS, повтор без изменения TS не требуется.

Порядок работ: полностью M0 → M2 → M3 → M4. Текущие показатели неизменны: M0 28/65, матрица 846/969, 123 missing. Отложенная работа M4 сохранена.


## Retained failed setup classification v1.0.8

Tester обнаружил ошибку публикации: 115 GET `/api/health` из failed `models-r1` получили generic successful setup policy. Эта попытка имела 0 target executions: 28 transport/status-null и 87 HTTP404/error-null. Наблюдения сохранены как неудачная подготовка, не readiness/target/parameter proof.

Парные отдельные [implementation amendment](rust-m0r1-option-readonly-implementation-amendment-v108.md) и [public tester amendment](rust-m0r1-option-readonly-tester-amendment-v108.md) сохранены без изменения прежних briefs/hashes. [Additive amendment](fixtures/rust-m0r1-option-readonly/public-supplement-amendment-v1.json), связанный [operation v3](fixtures/rust-m0r1-option-readonly/public-bundle-operation-v3.json), исправляет policy ровно 115 перечисленных IDs. Cleanup/ownership не ослаблены. Успешный models-r2 `/api/info` и 9 captures проверяются отдельно. Исходный supplement/все CLI-артефакты неизменны, новых запусков 0. Tester получил зависимое GO; actual r6 и affected review ещё ожидаются.


## Independent archive audit / two test owners

[Root input/archive audit](evidence/rust-m0r1-option-readonly/public-input-archive-audit-v1.json) прошёл: 58 уникальных Ref, 3424 проверяемых ссылочных утверждения, 25 regular archive members с точным равенством байтов публичным файлам, 115 точных failed-readiness overrides. Это gate целостности, не behavioural qualification.

Проверки разделены по двум disjoint test paths: основной `test_readonly_options.py` владеет joins/lifecycle/archive/negative orchestration; `readonly_semantics.py` — actual data/render semantics через pure API `check_public_semantics(bundle)->list[str]`. [Paired helper contract](rust-m0r1-option-readonly-semantics-tester-brief-v100.md), [public main v1.0.9 / helper v1.0.1 amendment](rust-m0r1-option-readonly-tester-amendment-v109.md) задают точные policy-negative diagnostics и независимые UTC calendar/month/glyph/partial-week правила, auth text projection и session table. Frozen данные/briefs не переписаны; operation-v4 не потребовался.

Основной checker передан fresh-context owner после обнаружения контекстной утечки tool-списка агентов; работа сохранена, Source-контекст к тестировщику не передаётся. Неверный Root write path восстановлен автором; корректный C checkpoint сохранён. Main final AST PASS: 78970 bytes, SHA f45fabedec2525a1786f81ba41e3915d626867a3f7a56410d793c103b7f743a1. Semantic helper ещё завершает full ST scope; actual r6 не запускался. Root ждёт оба stable handoff, затем общий replay/negative suite и affected review. M0 28/65, matrix846/969, принятие23records ещё не выполнено.


## Actual checker r6–r9 / clarified legacy schemas

Root выполнил общий checker четыре раза, каждый раз связав точные hashes обоих test sources и неизменённых входов. r6 завершился exit5/0tests из-за обработки допустимого public_base64:null; r7 — support-server labels; r8 — planned-ID против actual binding-ID; r9 — modern leaf fields, ошибочно требовавшиеся у original owner refusals. Логи и результаты сохранены без перезаписи; raw traces не передавались clean testers. Повторных Original CLI-запусков не было. Эти failed setup проверки не являются PASS негативного набора.

После r6/r7 аналитик выполнил обязательную root-problem recheck: [public v1.0.10 / helper v1.0.2](rust-m0r1-option-readonly-tester-amendment-v110.md). [SL clock provenance](evidence/rust-m0r1-option-readonly/session-clock-provenance-v1.json) проверяет все 100 строк таблицы по независимым canonical epochs и Europe/Moscow +03; ST остаётся явно UTC. Текущий host zone-file hash не объявлен prelaunch hash; сохранены provenance/limitations.

После r8/r9 обязательная recheck повторена: [public v1.0.11](rust-m0r1-option-readonly-tester-amendment-v111.md) разделяет execute, nine planned reuses, four modern additional uses и four legacy owner refusals. У старых leaves сохраняется собственная схема без выдуманных полей; aggregate disposition/false-new-U проверяются на своих уровнях. Owner scopes/purpose/оригинальные result/argv/cwd/env и точные Ref/pointer обязательны.

Отдельный Root вызов документированного pure helper на полном исходном позитивном bundle реально PASS: failures=[], no exception, Source SHA4019804c322d1d830386cf26c1cd2380091d7ef17fa7f00817d13bc22818f51b. Это не PASS общего checker/негативов и не qualification. Следующий общий запуск — r10 после stable handoff основного автора; затем affected review только при PASS. Matrix846/969, M0 28/65, final23promotions не применены.


## Typed references and sanitized unit execution v1.0.12–13

[Public v1.0.12](rust-m0r1-option-readonly-tester-amendment-v112.md) различает readable public artifacts и opaque provenance: Original source_cli_ref/source_environment_ref не открываются и не обязаны входить в public-readable allowlist. Дескрипторы и логические связи проверяются по публичным проекциям. [Fixed unit operator](rust-m0r1-option-readonly-unit-operation-v1.md) разрешён только main tester: hash-bound fixed paths, JSON-only sanitized output, закрытые raw logs, максимум два неуспешных запуска до аналитика. Apps/Original CLI/builds/Git остаются Root-only. Это не OS-level изоляция.

r12 завершился0tests/NameError локального lookup. [Фактический r13](evidence/rust-m0r1-option-readonly/public-unit-r13-result.json) впервые принял общий positive setup и выполнил43tests, но35negative assertions остановились на SUPPLEMENT:OPTB01.INPUT_REF,5policy checks получили пустой результат semantic-only helper. Оператор завершился; повторный запуск по одному лишь observation timeout не выполнялся. После двух failures автор HOLD, аналитик перепроверил контракт.

[Public v1.0.13](rust-m0r1-option-readonly-tester-amendment-v113.md) сохраняет INPUT_REF и все43checks: в copied virtual negatives восстанавливаются non-target public Ref mirrors до current virtual bytes/hash, при неизменных независимых expected values/private Source tuples. Все негативы вызывают один полный validate_model; output helper не получает lifecycle responsibility. Root повторно разрешил bounded operator начиная сround14. Ожидаются actualPASS иaffectedreview; live969case matrix и23parameterverdicts не повышены.


## Actual 43/43 PASS / independent Root verification

[Sanitized unit14](evidence/rust-m0r1-option-readonly/public-unit-r14-result.json) завершился exit0,43tests,153.704s wrapper. Автор остановил изменения. Root независимо повторил тот же designated suite: [actual r15 result](evidence/rust-m0r1-option-readonly/public-check-r15-result.json), [exact public log](evidence/rust-m0r1-option-readonly/public-check-r15.log) — exit0,43tests,150.521s unittest/151.023s wrapper. Никаких новых OriginalCLI/apps.

Оба запуска связаны с одинаковой парой Source: main dc1a6048d7ed68ca7606404b1acb8b5b93014822de245a60d981bd12fa6f9d37 (97573bytes), helper4019804c322d1d830386cf26c1cd2380091d7ef17fa7f00817d13bc22818f51b (25642bytes). Root лишь byte-mirrored проверенные Cфайлы в Root; логика принадлежит соответствующим clean testers. Input/archive audit и canonicalBun ранее PASS, новых TS/Protocol изменений нет.

Исправление v1.0.13 сохраняет независимые expected values и INPUT_REF, перестраивая только non-target Ref mirrors virtual negative copies; policy negatives вызывают полный sharedvalidator. Все43checks/105rows/96captures/9reuses/23records/76variants сохранены. Affected review ещё не CLEAR, финальная qualification и23rowpromotions не применены. M0.29/profiles/native/wholecommands остаются partial.


## Affected review2 / public correction v1.0.14

Reviewer подтвердил хеши проверенной пары и r15 log, но вернул5P2: полное связывание atom evidence/predicate evaluation; exact table/repeated-scalar/summary semantics; полный учёт U receipts/query keys и private exec generation; temporal import/probe ordering; target timing/signals и normal support HTTP/readiness. Archive byte/type/privacy замечание устранено. Нового Root-artifact defect не подтверждено. Reviewer ничего не запускал и не изменял.

Raw review/line numbers сохранены только у Root/аналитика, clean authors получили [парный public v1.0.14](rust-m0r1-option-readonly-tester-amendment-v114.md) с observable counterexamples/guards. Main и helper вернули планы, Root одобрил запись в disjoint C main/helper files. Все43 исходных diagnostics обязательны, добавляются новые содержательные негативы. Helper остаётся AST-only; main execution HOLD до Root stable-helper-SHA/GO. Sanitized operator window16 будет активирован после готовности обоих. Actual43PASS не объявляется полной qualification; final23rowpromotions и M0.29 acceptance не выполнены.


### v1.0.14 preparation checkpoint

- Helper correction complete, AST PASS, SHA256 `54abbd406381dbab1e7f3cd74d44548ad0d117047a9e2f021df20ad3cf21738c`; no behavioral execution against this revision yet.
- Main correction in progress; first saved evidence-join changes AST PASS. Unit window16 remains on HOLD until final main source and explicit Root execution GO.
- [Frozen input/archive audit v1.0.14](evidence/rust-m0r1-option-readonly/final-input-audit-v114.json): PASS, 58 unique Ref artifacts, 3424 Ref claims, 25 exact regular-file archive members, 115 failed setup overrides preserved without readiness credit.
- No 23-record promotion; M0 remains28/65, matrix846 accepted/123 missing/969 total. Full M0 precedes M2, M3 and M4.


### v1.0.15 mandatory reuse-identity recheck

[Unit16](evidence/rust-m0r1-option-readonly/public-unit-r16-result.json) and [unit17](evidence/rust-m0r1-option-readonly/public-unit-r17-result.json) both failed before test execution (0tests). Sources were unchanged during each run. After the second failure, edits/reruns were held for analyst recheck.

[Implementation amendment](rust-m0r1-option-readonly-implementation-amendment-v115.md) and [public tester amendment](rust-m0r1-option-readonly-tester-amendment-v115.md) preserve all56tests,150predicates and frozen105/96/9/23/76 inputs. Planned reuse may carry both exact IDs; all five published legacy/modern binding families retain their original schemas and qualified owner/purpose/Ref/pointer/scope checks. The public correction plan is approved for main-only writes and AST checks. Unit window18 requires a new stable handoff and explicit Root GO; no third attempt in the failed window16.


### v1.0.16 mandatory predicate-fact recheck

[Unit18](evidence/rust-m0r1-option-readonly/public-unit-r18-result.json) and [unit19](evidence/rust-m0r1-option-readonly/public-unit-r19-result.json) failed before test execution (0tests). Source pairs were stable during both runs. The undeclared launch-environment requirement was corrected without changing published records; the second failure triggered analyst HOLD.

[Implementation amendment](rust-m0r1-option-readonly-implementation-amendment-v116.md) and [public tester amendment](rust-m0r1-option-readonly-tester-amendment-v116.md) distinguish declared, supplied, effective, descriptive and qualified-reuse facts across all150contracts. Omitted max-count preserves absent declaration but proves effective100 through the qualified101-session/100-result fixture; missing project has its own rejection; historical current-year semantics use captured UTC calendar. Main correction plan approved for owned writes/AST only; all57checks and frozen inputs preserved. Unit20 requires a stable final handoff and explicit Root GO.


### v1.0.17–18 current failed checkpoint and precise recheck

The omitted-json predicate already designates ST-B-all-T, stats-captures-v1.json#/captures/8; [paired public v117 clarification](rust-m0r1-option-readonly-tester-amendment-v117.md) required no frozen-data changes or new captures. [Unit20](evidence/rust-m0r1-option-readonly/public-unit-r20-result.json) failed before tests on auth default-format facts; declared public_stdout/stream decoding was corrected. [Unit21](evidence/rust-m0r1-option-readonly/public-unit-r21-result.json) again failed before tests on omitted max-count. Both actual runs recorded0tests and stable source pairs.

The [v118 implementation](rust-m0r1-option-readonly-implementation-amendment-v118.md) and [public tester clarification](rust-m0r1-option-readonly-tester-amendment-v118.md) fix the precise issue: each option fact uses its OWN declaration, and historical eligibility uses its ORIGINAL qualified fixture. Approved descriptor-only parser/stats evidence retains its original proof form. All57checks/150predicates remain; checker correction, execution and review are still pending. This source checkpoint is unqualified, not a record promotion.


### v1.0.19 historical default-limit proof publication

[Public proof](fixtures/rust-m0r1-option-readonly/qualified-session-default-proof-v1.json) carries exact historical HTTP body and explicit101 stdout; omitted100 stdout remains the original accepted binding literal. IDs are independently derivable from source bytes. Original archive/member hashes, successful lifecycle, selected-project query and order relations were verified; no new application execution occurred.

[Additive input amendment](fixtures/rust-m0r1-option-readonly/public-input-amendment-v1.json) and [operationv4](fixtures/rust-m0r1-option-readonly/public-bundle-operation-v4.json) bind the subset without rewriting any oldv1/v3 input. [Root curation audit](evidence/rust-m0r1-option-readonly/historical-session-default-curation-v119.json) and [input/archive audit](evidence/rust-m0r1-option-readonly/final-input-audit-v119.json) PASS:63uniqueRef artifacts/3436claims/25unchangedarchive members, historicalinventory101/explicit101/omitted100. These are byte/input gates, not behavioral-validator acceptance.

Paired [implementation](rust-m0r1-option-readonly-implementation-amendment-v119.md) and [public tester](rust-m0r1-option-readonly-tester-amendment-v119.md) describe exact schema, byte-derived relationships and coherent negative cases. Main integration plan approved for owned writes/AST, preserving all63currentmethods/150predicates/helperboundary. Window22 requires a final stable handoff and Root GO; qualification/23recordpromotion stillpending.


### v1.0.20–22 current checker checkpoint

[Unit22](evidence/rust-m0r1-option-readonly/public-unit-r22-result.json) through [unit27](evidence/rust-m0r1-option-readonly/public-unit-r27-result.json) all failed before test execution (0tests), with unchanged source pairs during each actual run. Bounded fixes corrected v4 predecessor metadata, HTTP projectID casing, loaded-document lookup and distinct v108/v119 amendment provenance. An OWN-source static name audit found no remaining unresolved globals.

All64 methods/150predicates remain. The latest [public v122 clarification](rust-m0r1-option-readonly-tester-amendment-v122.md) preserves absent/null owner fields for exactly three approved parser reuses while requiring the exact owner/ID/argv/qualification/pointer/baseline/result/purpose mapping. That correction is pending. This checkpoint remains unqualified; no matrix/ledger promotion and no new application execution occurred.


### Actual full checker run35 / four bounded negative-case fixes

[Actual safe summary](evidence/rust-m0r1-option-readonly/public-check-r35-summary.json):64methods executed in297.695s;60passed,3assertion failures,1error. The positive frozen-bundle test passed. [Sanitized operator result](evidence/rust-m0r1-option-readonly/public-unit-r35-result.json) retains exact source identities; raw traceback log remains opaque. [Post-run input/archive audit](evidence/rust-m0r1-option-readonly/final-input-audit-post-r35.json) confirms all63bound artifacts/3436claims/25archive members and historical101/101/100 bytes unchanged.

Approved correction plan preserves64methods/150predicates: safe CARDINALITY error for missing repeated flag; existing bad-pointer VARIANT_MAP precedence for pointer-only malformed join (false-condition ACCEPTANCE case retained); real two-row AU-C03 auth reorder; isolated extra query with passing independent audit flags preserved. Main writes/AST only; new36 requires stable handoff/RootGO. Qualification/23recordpromotion remain pending all checks and affectedreviewCLEAR.


### Actual full checker PASS64 / independent repeat37

[Author run36](evidence/rust-m0r1-option-readonly/public-unit-r36-result.json) and [independent Root run37](evidence/rust-m0r1-option-readonly/public-check-r37-result.json) both completed with exit0 and64methods passing. [Exact independent log](evidence/rust-m0r1-option-readonly/public-check-r37.log) is published. Both runs used unchanged main `2de3a17ca513080097f126e4a1e450d7caf54dfb8f8f70a8273f8ffd4920595f` and helper `54abbd406381dbab1e7f3cd74d44548ad0d117047a9e2f021df20ad3cf21738c`. Root byte-mirrored the owner-authored tested main into this worktree without editing test logic.

[Final input/archive audit](evidence/rust-m0r1-option-readonly/final-input-audit-final-r37.json) PASS:63uniqueRefs/3436claims/25archive members and historical101/101/100 bytes unchanged. No new Original application execution occurred. Five affected review2 groups await review3; final qualification and23recordpromotion remain pending. M0 remains28/65; full M0 precedes M2→M3→M4.


### M0.29.b accepted / bounded23-record promotion

[Affected review3](evidence/rust-m0r1-option-readonly/affected-review-r3.json) CLEAR: all five review2 groups and additive historical proof checked, no confirmed blockers. [Final qualification](rust-m0r1-option-readonly-qualification.json) accepts23parameter records/76variants/127atoms/23crossconstraints, backed by105rows =96captured Original executions+9qualified planned reuses. Author36 and independent37 both passed64methods on the same unchanged files.

[Promotion audit](evidence/rust-m0r1-option-readonly/promotion-audit-v1.json) PASS: matrix869accepted/100missing/969total; only exact23IDs promoted, original operations/non-target cells/profiles/history preserved. ParentM0.29 remains partial with97parameter records+2profiles. M0 remains28/65. Next atomic group is M0.29.c; fullM0 precedesM2→M3→M4. Frozen capture-phase aggregate and old results were not rewritten.
