# M0.32.r01: сверка конфигурационных эталонов

Область — Config/default/precedence исходного inventory на baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Статус приёмки и фактическая проекция
определяются только [каноническим актом](rust-m0r2-config-profile-reconciliation-qualification.json).

Сверка связывает [43 профиля и восемь групп требований](evidence/rust-m0r2-config-profile-reconciliation/profiles2.json),
[76 публичных provider paths](evidence/rust-m0r2-config-profile-reconciliation/paths2.json)
и [27 loading-boundary contracts](evidence/rust-m0r2-config-profile-reconciliation/boundaries2.json).
Каждый профиль сохраняет namespace/module/task, принятый attempt, qualification/reference
identity и точные JSON pointers. Общий provider literal не объединяет разные пространства имён.
Исходные21 акта и их доказательства переиспользуются неизменными.

Дополнительные пути состоят из28 wrappers/aliases,3 helper modules и2 barrels.
[Карточки обёрток](evidence/rust-m0r2-config-profile-reconciliation/wrapper-clauses2.json)
фиксируют точный выбранный API, signature/type и Settings преобразование. Простого
сходства имени недостаточно. MiniMax/Moonshot/ZAI wrappers отделяют body→http.body
от остальных Settings→providerOptions; re-export не добавляет локальных defaults.

[Общие clauses](evidence/rust-m0r2-config-profile-reconciliation/clauses2.json)
содержат публичные Vertex project/location/auth selection guards, OpenAI helper/default
branches, OpenResponses14 type alias, namespace barrels и HTTP/route/Core различия.
Это статические проекции с искусственными входами, не вызовы функций. Rewriting,
loading, key-auth predicate и settings filtering имеют разные условия. Старые акты
не переписаны; терминологическое уточнение Core сохранено явно.

[Кандидат решения](evidence/rust-m0r2-config-profile-reconciliation/decision2.json)
не является актом приёмки: независимые QA и source/documentary review проверяют
достаточность всех joins и отсутствие обязательных r01 gaps. Механические
[проверки](evidence/rust-m0r2-config-profile-reconciliation/checks2.json) подтверждают
identity/pointers/кардинальности; семантическое ревью отдельно.

При принятии закрывается только r01 source-config scope. Discovery r02, login/refresh r03,
logout r04, catalog r05, actual selection r06, parent reconciliation r07, wire M0.33,
media M0.34 и фактический loading/plugin/embedding lifecycle остаются отдельными задачами.
К only, Н unobserved. Приложения, Original/Rust, tests, imports/config/effects/env/
credentials/recordings/network не запускались. M0.32 partial, M0 30/65, родители43/58/92,
CLI matrix968/1/969 и предыдущие43 profile histories сохраняются.

Публикация2 заменяет отклонённую сверку1. Общий HTTP clause ограничен merge semantics;
порядок endpoint/auth определяется фабрикой, включая OpenAI exception. Неуспешный
акт1 сохранён, runtime приёмка не добавлена.
