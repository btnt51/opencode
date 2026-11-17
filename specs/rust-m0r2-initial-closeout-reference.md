# Начальное credential discovery r02 — сводная приёмка

Сводный акт принят на попытке **2/14**. [Акт приёмки](rust-m0r2-initial-closeout-qualification.json).

Это сводка двенадцати принятых актов, а не новый запуск Original. Oracle заморожен
независимо от candidate; валидатор получил PASS по CL01–CL06, 21 тест прошёл.

| Источник | Попытка приёмки | Исходные runtime |
| --- | --- | --- |
| [ADC](rust-m0r2-vertex-adc-qualification.json) | 7 | 6 |
| [ALIBABA](rust-m0r2-alibaba-credential-discovery-qualification.json) | 3 | 2 |
| [APPLICABILITY](rust-m0r2-credential-discovery-reconciliation-qualification.json) | 4 | К: нового runtime нет |
| [AV](rust-m0r2-provider-activation-qualification.json) | 5 | 3, 5 |
| [CG](rust-m0r2-config-catalog-discovery-qualification.json) | 5 | 5 |
| [DIRECT](rust-m0r2-native-auth-resolution-qualification.json) | 9 | 9 |
| [EXTERNAL](rust-m0r2-external-initial-qualification.json) | 8 | 7 |
| [IAM](rust-m0r2-iam-qualification.json) | 5 | 4 |
| [LOCAL](rust-m0r2-local-discovery-qualification.json) | 6 | 6 |
| [R01](rust-m0r2-config-profile-reconciliation-qualification.json) | 3 | К: нового runtime нет |
| [RC](rust-m0r2-discovery-closeout-qualification.json) | 2 | К: нового runtime нет |
| [SWITCH](rust-m0r1-auth-route-switch-v-qualification.json) | 1 | 1 |

## Покрытие

| Claim | Статус | Вид композиции |
| --- | --- | --- |
| ACTIVATION.ELIGIBILITY | covered_K_N | composed |
| ADC.RESOLUTION | covered_K_N | composed |
| ADC.RULES | covered_K | source |
| BOOT.PUBLICATION | covered_K_N | composed |
| CONFIG.PUBLICATION | covered_K_N | composed |
| DIRECT.RESOLUTION | covered_K_N | composed |
| DIRECT.RULES | covered_K | source |
| EXTERNAL.BROADER | owned_elsewhere | owned |
| EXTERNAL.INITIAL | covered_K_N | composed |
| G1.ENV | covered_N | literal |
| G1.LIFECYCLE | owned_elsewhere | owned |
| G1.RULES | covered_K | source |
| G1.SAVED | covered_N | literal |
| IAM.RESOLUTION | covered_K_N | composed |
| IAM.RULES | covered_K | source |
| LOCAL.CATALOG | owned_elsewhere | owned |
| LOCAL.INITIAL | covered_K_N | composed |
| OTHER.OWNERS | owned_elsewhere | owned |

Пять прежних open_N получили covered_K_N: DIRECT, ADC, IAM, LOCAL и EXTERNAL.
Тринадцать остальных проекций id/status/owner/limits сохранены. Исторический файл
coverage1.json не меняется. Его limits перенесены дословно как границы прежних
наблюдений; упоминания прежних открытых вопросов не отменяют новых статусов и актов.

Итог: 2 covered_N, 4 covered_K, 8 covered_K_N и 4 owned_elsewhere. Сохранены все
20 broader owners и applicability 43 namespaces / 38 provider IDs / 76 paths /
27 boundaries / 31 plugin declarations. Полные bindings, case IDs и runtime origins —
в [замороженном oracle](evidence/rust-m0r2-initial-closeout/oracle1.json).

## Граница приёмки

Ревью CLEAR подтвердило: сводка закрывает только начальный r02. M0.32 и эпик остаются открытыми;
M0 30/65, родители 43/58/92 и CLI 968/1/969 сохраняются. Refresh/logout, полный
каталог, model/wire/media, остальные plugin/cache/platform эффекты имеют своих
владельцев. Исходники и общие механизмы не переименованы в буквальные наблюдения
каждого provider-site. Следующая зависимая стори — 1-006, provider lifecycle r03.

[Ревью CLEAR](evidence/rust-m0r2-initial-closeout/review2.json) проверило 42 ссылки.
Новых запусков Original — 0. Исторические акты и первая неуспешная попытка сохранены.
