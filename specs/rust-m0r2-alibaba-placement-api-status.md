# Alibaba placement/API — четыре исхода приняты

ALP-MISSING, ALP-UNMAPPED, ALP-MESSAGES и ALP-RESPONSES приняты раздельно,
каждый на попытке 1/14. Десять проверок исходников и точных входов — PASS;
документальная QA — PASS по каждому результату; независимое ревью — CLEAR.
[Карточки и ограничения](rust-m0r2-alibaba-placement-api-reference.md).
[Акт с отдельными вердиктами](rust-m0r2-alibaba-placement-api-qualification.json).

Все утверждения — К по закреплённым исходникам. Original не исполнялся;
исключения, header callback и запросы не наблюдались. Для Responses доказано
только отсутствие compatibility override во входе конкретного factory call.

С ранее принятыми четырьмя исходами теперь приняты восемь конкретных Alibaba cases.
Core overlay/settings, auth, каталог/доступность модели и runtime остаются открытыми.
M0.32 и весь M0 не закрыты: M0 — 30/65, родители — 43/58/92, матрица — 968/1/969.
Далее — анализ Core overlay/settings с отдельным согласованием границ задачи.
