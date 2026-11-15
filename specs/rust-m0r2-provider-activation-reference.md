# Доступность providers после завершения activation

Provider list/get могут вернуть начальные definitions до завершения plugin activation.
Integration list ожидает `Plugin.awaitActivation`; location reload204 сам по себе
не является этим барьером. Для устойчивого эталона AV01–06 после start/reload сначала
выполняется один same-location integration list, затем Provider list/get.
Произвольных задержек, polling до совпадения и повторных запросов нет.

Задача `M0.32.r02.activation`, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
[Канонический акт](rust-m0r2-provider-activation-qualification.json).
[Правила К](evidence/rust-m0r2-provider-activation/source-proof1.json),
[причина readiness](evidence/rust-m0r2-provider-activation/readiness-proof5.json),
[неизменный эталон](evidence/rust-m0r2-provider-activation/expected1.json).
Источники/ожидаемые тесты не обозначаются фактическим исполнением.

Общий порядок eligibility: disabled veto → несовпавший sourceConnection veto →
enabled → connection present → auto fallback только без explicit integrationID и
matching integration. Наличие definition/get200 не означает попадания в available list.
Config entry включает provider после post-phase activation. Другие provider-specific
predicates сохраняют установленные К; representative Н не означает запуск всех namespaces.

Н component3: настоящий Provider/Integration/Credential/Bus и memory SQLite, шесть
synthetic definitions, свежие get/all/available в каждом из четырёх состояний.
Все шесть definitions остаются; disabled definition читается, в available не попадает.

| Env | Available suffixes (av-) |
| --- | --- |
| none | e,i |
| AV_A=A | a,b,e,i |
| только AV_B=B | a,e,i |
| none повторно | e,i |

29 проверок PASS. Source-bound enabled b исчезает при смене connection identity.
Implicit i доступен, explicit отсутствующий integration m недоступен. Успешный Н3
переиспользован по точному hash исполнявшегося component и всех decisive outputs;
компонент в attempt5 не выполнялся повторно. Scope window включает program и Layer
release: [основание порядка Effect](evidence/rust-m0r2-provider-activation/scope-proof3.json).

Н server5: настоящий ServerProcess, canonical owned opencode.json. Exact options,
пять writes с bytes/SHA/readback, raw statuses/bodies сохранены до проверок. В каждой
phase выполнены list и три definition GET; presence относится только к list.

| Phase | Alibaba | Google Vertex | Amazon Bedrock |
| --- | --- | --- | --- |
| F0 пустой Config/без markers | auto/нет | auto/нет | auto/нет |
| F1 DASHSCOPE key | auto/есть | auto/нет | auto/нет |
| F2 ключ удалён | auto/нет | auto/нет | auto/нет |
| F3 Config name AV Alibaba | enabled/есть | auto/нет | auto/нет |
| F4 Config{} + project | auto/нет | enabled/есть | auto/нет |
| F5 project удалён + AWS_PROFILE | auto/нет | auto/нет | enabled/есть |
| F6 всё очищено, Config{} | auto/нет | auto/нет | auto/нет |

28Provider GET200,5readiness GET200,4reload204,21targeted states;206server checks PASS.
[Публичные наблюдения](evidence/rust-m0r2-provider-activation/observations5.json),
[независимый вердикт](evidence/rust-m0r2-provider-activation/public-validation5.json).
Component close29.92ms; server close97.33ms; listener ECONNREFUSED проверен внутри
child после scope и до process exit. Process/root cleanup PASS, forced signals нет.
Private namespaces содержали только lo с допустимыми local/broadcast routes, az отсутствовал.
Использованы metadata APIs и synthetic inputs, native auth/ADC/IAM не приобретались.

Failures1–4 сохранены: launcher syntax, неверный loopback predicate и две F3 observations
до readiness. Неудачные3/4 не переобозначаются успешными. Имя config.json не доказано
причиной: [source forwarding](evidence/rust-m0r2-provider-activation/config-proof4.json)
принимает explicit paths без такого basename-guard. Произвольные filenames здесь не
квалифицированы; Н5 относится к canonical recipe. Pre-barrier auto наблюдался, но не
является гарантированным результатом гонки до activation.

Никаких product changes. Только bounded GAP-ACTIVATION; credentials validity, remote
model readiness, другие auth/lifecycle/gaps и whole r02/M0.32 не принимаются.
M0 30/65, родители43/58/92, CLI968/1/969 остаются прежними.
