# M0.29.b — read-only CLI option semantics

Статус: сбор runtime-наблюдений. Выполнены45/96новых CLI-запусков (`models`, `reload`, `session list`, `auth list`),51ещё предстоит (`stats`). Ни одна из23parameter records пока не принята; M0 остаётся28/65.

Предшественник M0.29.a принят:14/14 replay PASS,review CLEAR, commits root2641acf323/continuatione5ba2fc832. Условие последовательности выполнено.

Объём: session/list4,models2,reload2,auth/list3,stats12 —23records и76исходных compound variants. [Implementation brief](rust-m0r1-option-readonly-implementation-brief.md), [public tester brief](rust-m0r1-option-readonly-tester-brief.md), [105 planned rows](rust-m0r1-option-readonly-public-corpus.md).105 — план рецептов, не счётчик выполненных или обязательных новых запусков.

Следующий gate: зафиксировать exact accepted-use bindings/reuse mask и все per-owner refused/auth-rejected contrasts; затем concrete fixtures/schema и capability captures. Непокрытый contrast остаётся явным blocker соответствующей записи; новые обязательные cases добавляются только парной revision corpus. No borrowed representative behavior, no silent scope transfer.

M0:28/65; матрица846/969. Родитель M0.29 partial. M2→M3→M4 только после полного M0. Deferred native work сохраняется.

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
