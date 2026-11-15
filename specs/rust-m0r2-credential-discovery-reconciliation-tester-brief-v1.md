# Public tester brief v1 — discovery applicability

Task `M0.32.r02.discovery-applicability`, D01–06. Документарная QA, runtime запрещён.
Сначала план; читать только точный публичный allowlist после публикации.

**D01.** Различать43namespace/module profiles и38literal providerIDs; shared groups
Bedrock2, Vertex4, compatible2. Отдельно76providerpaths,27loadingcontracts,
catalog223/filtered221,31Coreplugins. Из38ID24в bundledcatalog/14вне его.
Catalog absence не unavailable. Arbitrary Config IDs не конечный namespace inventory.

**D02.** Каждый43namespace имеет отдельную строку identity, accepted config authority,
discoverygroups, publicpaths, credential-source applicability, evidence limits.
Shared ID не разрешает удалить строки. Все76paths/27boundaries имеют mapping либо
обоснованный disposition/owner. Namespace count и catalog count не равны по смыслу.

**D03.** Различать:
- methods env/key/oauth/command и stored value kinds key/oauth;
- registered connections и Config/catalog registration;
- explicit/native auth и Core active connection;
- ADC и express key; IAM chain и Bedrock bearer;
- credential absence, auth error и availability.

Expected public special env sets:
- Vertex key declaration `[GOOGLE_VERTEX_API_KEY]`;
- Bedrock key declaration `[AWS_BEARER_TOKEN_BEDROCK]`;
- Workers `[CLOUDFLARE_API_KEY,CLOUDFLARE_WORKERS_AI_TOKEN,CLOUDFLARE_API_TOKEN]`;
- Azure: catalog names с `_API_KEY` suffix, затем `AZURE_COGNITIVE_SERVICES_API_KEY`.

Это declarations, не обнаруженные connections. Остальные provider-specific sets
должны быть явно опубликованы в строках/общих public cards, без «как у другого provider».

**D04.** Accepted Alibaba N доказывает только synthetic registered Integration:
absent→empty/undefined; present→env connection/key; removed→resolve undefined;
empty declaration→empty; declared B,A→active B. Это не observation43providers,
Config bootstrap, SQL sorting, ADC/IAM или requests. Generic CLI N сохраняет свою
область. Source expectations не фактический test run.

**D05.** Каждый gap имеет ID, точное непроверенное утверждение, K/related N,
причину недостаточности, owner и следующий минимальный шаг. Передача owner не
доказательство выполнения. Не требовать43 identical runs.

**D06.** Полный documentary map допустимо принять с явно незакрытым whole r02.
Недопустима r02/parent promotion по counts. Никаких runtime/import/credential/env
reads, validator-программ, source introspection. Большие authorities/production/
helpers — только existence/hash, contents не открывать. Source semantics проверяет
отдельный reviewer; public QA проверяет заявленную полноту, различия, evidence limits.

Проверить каждую собственную публичную строку, все publiclinks и own изменённую
atomic строку bounded read/hash командами, один вывод за вызов. Первый реальный
failure → STOP/report. Сохранённые результаты не изменять. Набор файлов allowlist
будет предоставлен координатором; чужие briefs/diffs/source-map не читать.

Public D04 clarification (analyst, same contract): accepted switch-V also proves
partial owned Config/plugin bootstrap: published key/env/oauth/command methods and
OWNED_AUTH_TOKEN env connection. Config used plugins only, no providers/env. This
does not close provider-config ingestion, catalog bootstrap, empty-list Config
override, activation or credential resolve. It narrows the residual, not the goal.
