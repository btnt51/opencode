# M0.32.r01: конфигурационные эталоны, сверка3

Приёмку определяет [канонический акт](rust-m0r2-config-profile-reconciliation-qualification.json).
Текущая публикация3 сохраняет неуспешные1/2 как историю; полного PASS1/2 не заявлено.
Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Доказательства: [43 профиля ×8 групп требований](evidence/rust-m0r2-config-profile-reconciliation/profiles3.json),
[76 публичных путей](evidence/rust-m0r2-config-profile-reconciliation/paths3.json),
[28 wrapper-карточек](evidence/rust-m0r2-config-profile-reconciliation/wrapper-clauses3.json),
[helper/barrel/HTTP/Core clauses](evidence/rust-m0r2-config-profile-reconciliation/clauses3.json)
и [27 границ загрузки](evidence/rust-m0r2-config-profile-reconciliation/boundaries3.json).
Профили сохраняют namespace/module/task, принятые qualification/reference identities и
точные facet pointers. Source43cases переиспользуются неизменными. Все текущие proof
joins указывают artifact и существующий clause ID/pointer; accepted authorities и явно
исторические snapshots сохраняют исходные имена и hashes.

Обёртки различают выбранный API и преобразование Settings. Moonshot Chat — точный
re-export без локального adapter/example. Messages/Responses сохраняют вложенные
generation/http в providerOptions; top-level body становится Config.http.body.
Общие HTTP merge-правила отделены от порядка фабрик: OpenAI применяет endpoint/auth
до selector defaults-rest, поэтому untyped extra endpoint может его переопределить.
Другим фабрикам не приписывается универсальный противоположный порядок.

[Кандидат решения](evidence/rust-m0r2-config-profile-reconciliation/decision3.json)
остаётся входом приёмки; [механические проверки](evidence/rust-m0r2-config-profile-reconciliation/checks3.json)
не заменяют независимые QA/source review. Закрывается только r01 Config/default/
precedence source scope после gates. Credentials discovery/login-refresh/logout,
catalog/actual selection/r07, LLM/media wire и actual loading/plugin/embedding lifecycle
остаются у своих владельцев. К only, Н unobserved. Приложения/tests/imports/config/
effects/env/credentials/recordings/network не исполнялись. M0.32 partial, M0 30/65,
родители43/58/92, CLI matrix968/1/969 и предыдущие43 profile histories сохраняются.
