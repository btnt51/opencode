# Credential discovery: конечная карта применимости

Task `M0.32.r02.discovery-applicability`, D01–06, attempt1/14.
Pin `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
[Каноническое решение](rust-m0r2-credential-discovery-reconciliation-qualification.json).
Применяется [политика источников](rust-original-evidence-policy.md#analysis-card).

## Вопрос и границы

Какие известные поверхности действительно относятся к r02, какие исходные правила
и наблюдения можно переиспользовать и какие факты ещё не установлены? Эта задача
не исполняет Original, не читает environment/credentials и не назначает43новых runs.
Она завершает карту покрытия, не весь credential-discovery runtime.

[Домены](evidence/rust-m0r2-credential-discovery-reconciliation/domains1.json)
разделяют43namespace modules,38literal IDs,76providerpaths,27loadingcontracts,
223raw/221filtered catalogIDs и31registered Core providerplugins. Совпадение24IDs
и отсутствие14IDs в rawcatalog не определяет availability. Config IDs открыты.
Два фильтра: azure-cognitive-services и google-vertex-anthropic. Shared literal IDs
не сливают Bedrock/Mantle, четыре Vertex API и два compatible API.

## Что связано

- [43профиля](evidence/rust-m0r2-credential-discovery-reconciliation/profiles1.json):
  точный accepted r01 reference/pointer, literal identity, все publicpath bindings,
  native key-env declarations, Core catalog/config context и residual IDs.
- [76paths](evidence/rust-m0r2-credential-discovery-reconciliation/paths1.json):
  владельцы namespace либо отдельный shared/barrel disposition.
- [27boundaries](evidence/rust-m0r2-credential-discovery-reconciliation/boundaries1.json):
  accepted source boundary, relation к r02 и дальнейший owner; runtime не выведен
  из определения границы.
- [221catalog entries](evidence/rust-m0r2-credential-discovery-reconciliation/catalog1.json):
  raw env, catalog env-method и отдельные provider-plugin overrides. Декларация не
  означает непустую connection. Package — seed mapping до provider/config transforms,
  без model-specific npm/ID/settings; последующие стадии не объявляются исполненными.
- [31plugins](evidence/rust-m0r2-credential-discovery-reconciliation/plugins1.json):
  actual registry, новые method kinds, отдельные env overrides/direct ambient inputs.
  Это не число файлов и не полный список возможных configured external plugins.

Все joins воспроизводимы через [private source proof](evidence/rust-m0r2-credential-discovery-reconciliation/source-proof1.json).
Он связывает принятые M0.31/r01 authorities, exact pointers/hashes, primary source,
package-normalization stages и каждую строку; fresh tester его не открывает.
Основные источники: package exports и accepted facets, Core models-dev seed/filter,
AISDK-to-native selection, Config integration editor, provider availability,31provider
plugins, Integration/Credential schemas, Vertex/Bedrock credential boundaries.

## Что является наблюдением

[Шесть групп и bounded reuse](evidence/rust-m0r2-credential-discovery-reconciliation/classes-reuse1.json)
разделяют Core registration, active connection, direct native auth, ADC, IAM и
plugin/local activation. Methods env/key/oauth/command отличаются от stored key/oauth.

Accepted Alibaba N01–05: только зарегистрированный Integration с synthetic env,
его отсутствие/появление/исчезновение/empty replacement/order. Это не43наблюдения.

Accepted switch-V даёт actual store/switch/preservation в своей точной области.
Дополнительно установлен **partial BOOT N**:97-byte owned Config загружал auth fixture
plugin, а response до/после switch содержит все четыре method kinds и env connection
OWNED_AUTH_TOKEN. [Exact bindings](evidence/rust-m0r2-credential-discovery-reconciliation/reuse-proof1.json)
проверяют config bytes hash против фактических file records и связывают response
с принятой observation. Config содержит только plugins, не providers/env: это не
доказательство ingestion provider-config, empty env override или bootstrap всего catalog.

Наличие test expectations не приравнивается к выполненному тесту. Ограниченный поиск
accepted qualifications/metadata не дал matching ADC/IAM/activation N; это не
доказательство отсутствия во всех существующих архивах. Перед новым запуском поиск
и применимость accepted observations проверяются для конкретного утверждения.

## Конечный остаток

[Восемь residual classes](evidence/rust-m0r2-credential-discovery-reconciliation/residual1.json):
Config/catalog ingestion, availability/activation, initial direct-native auth,
ADC, IAM, built-in plugin bootstrap, local discovery и external loading outcomes.
Каждый ID имеет точный вопрос, K/related N, недостаточность, owner и минимальный
следующий шаг. Это список недоказанных утверждений, а не расписание новых запусков.
Поддержка Effect-valued lower-level AWS source не переносится в native Config;
legacy credentialProvider normalization — ещё отдельная граница.

Login/refresh/logout сохраняются в r03/r04, catalog enumeration — r05, model selection
и package overrides — r06, signing/wire/media — M0.33/M0.34, loading/plugin/platform
effects — у их действующих владельцев. Передача owner не закрывает доказательство.

Карта может быть принята отдельно при D01–06 PASS/CLEAR. Full r02 и M0.32 остаются
открытыми до разрешения обязательных residuals. M0 30/65, родители43/58/92,
CLI matrix968/1/969; предыдущие budgets/accepted acts и11guards сохраняются.
