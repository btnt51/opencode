# Alibaba: ошибки placement и defaults Messages/Responses

Четыре независимых результата ALP-MISSING, ALP-UNMAPPED, ALP-MESSAGES и ALP-RESPONSES
описаны в [карточках](evidence/rust-m0r2-alibaba-placement-api/cases1.json).
Классификация — К, контракт по закреплённым исходникам, baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Original не запускался.

Для missing-location `{}` — пример вызова из нетипизированного JavaScript,
не допустимая TypeScript Config. Для unmapped-region строка `future-region`
допустима типом, но не имеет host без workspace/baseURL. Класс ошибки и `_tag`
различаются. Карточки не содержат наблюдённых исключений, CLI output или exit code.

Messages и Responses сохраняют provider и model ID, но выбирают разные маршруты,
baseURL и пути. SSE — объявленное framing. Для Messages header callback объявляет
`anthropic-version: 2023-06-01`, а model factory получает `requireSignature: false`.
Callback не исполнялся, запрос не сериализовался. Responses не передаёт compatibility
на этом вызове factory; это не утверждение о конечном runtime default/отсутствии.

Общая цепочка descriptor и идентичности исходников переиспользуются из принятого
[default-config](rust-m0r2-alibaba-default-config-qualification.json) и
[overrides](rust-m0r2-alibaba-config-overrides-qualification.json).
Новые доказательства ограничены ветвлениями placement, API defaults и объявлениями
ошибки/framing. [Проверки](evidence/rust-m0r2-alibaba-placement-api/mechanical-check1.json)
содержат отдельную привязку каждого case. Итоговые независимые вердикты — в
[акте](rust-m0r2-alibaba-placement-api-qualification.json).

Auth, credentials, HTTP, каталог/доступность модели, serialization и Core overlay/settings
этими карточками не квалифицируются. Четыре новых исхода не закрывают всё семейство
Alibaba, M0.32.r01 или M0.32. M0 остаётся 30/65; родители 43/58/92; матрица 968/1/969.
