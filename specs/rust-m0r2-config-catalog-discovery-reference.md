# Реальная загрузка Config и каталога интеграций

Задача `M0.32.r02.config-catalog-observation`, CG01–06, baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. [Акт](rust-m0r2-config-catalog-discovery-qualification.json).

Источники К: [ожидаемые проекции](evidence/rust-m0r2-config-catalog-discovery/expected-index2.json),
[границы сервера/Config](evidence/rust-m0r2-config-catalog-discovery/source-proof2.json),
[фактические регистрации методов](evidence/rust-m0r2-config-catalog-discovery/source-proof4.json).
Ожидания закреплены до запуска и не получены из ответов.
Источник не доказывал реальную загрузку `providers`, каталога и reload; принятые
Alibaba editor и Config.plugins наблюдения были уже по области. Поэтому здесь нужен
один реальный изолированный ServerProcess с bundled snapshot и memory DB.

Н: attempt5 — все семь GET200 и пять reload204. Полные ответы сохранялись до проверок.
В каждом случае сравниваются presence, env отсутствует/[]/names, key, OAuth/command IDs,
connections и неожиданные ID. 221 catalog + пять builtin search integrations;
в C6/C7 добавляется один пользовательский provider. Итого 1584 case/projection пары.
Методы сравниваются без порядка, порядок env names сохраняется; labels/forms
не проверяются, но содержатся в полных ответах.

| Case | Изменение | Наблюдение |
| --- | --- | --- |
| C1 | Пустой Config, ключей нет | 226 интеграций, env connections отсутствуют |
| C2 | Только DASHSCOPE_API_KEY | Все объявления этого имени получают env connection |
| C3 | Alibaba name override + reload | Имя CG Alibaba, env наследуется |
| C4 | Env override + reload | Только CG_OVERRIDE для Alibaba |
| C5 | Env [] + reload | Метод env с пустым names; connections [] |
| C6 | Полная замена Config на custom provider + reload | Alibaba baseline восстановлен; custom key без env/connection |
| C7 | Custom env [CG_MISSING,CG_OVERRIDE] + reload | Порядок names сохранён; connection только CG_OVERRIDE |

[Выбранные публичные наблюдения](evidence/rust-m0r2-config-catalog-discovery/observations5.json).
[Полные ответы](../rust/e2e/tests/config-catalog-discovery/attempt5-artifacts/full-responses.json).
Namespace содержит только lo и локальные маршруты, az отсутствует в заданном PATH.
Использованы только синтетические env; внешней сети и запросов модели нет.
Scope settlement успешен, окно закрытия102ms; listener закрыт, process завершён,
owned runtime root удалён, принудительного завершения нет.

Попытки1–4 неуспешны и сохранены: sandbox netlink, неверный route preflight,
неразмеченный test failure C1, duplicate declaration собственного теста.
Offline replay4 PASS переиспользован по неизменным hashes assertions/oracle/C1;
перед target5 parse-only readiness трёх собственных TS файлов PASS. Это не runtime coverage.
Проверки выполнены из собственных package/test paths, не из корня репозитория.

Закрывается только GAP-CONFIG-CATALOG. Activation, direct-native resolution, ADC,
IAM, built-in plugin bootstrap, local discovery и external loading остаются у своих
владельцев. Не принимаются availability, login/token/refresh/model/wire либо whole r02.
M0 остаётся30/65, родители43/58/92, CLI matrix968/1/969.
