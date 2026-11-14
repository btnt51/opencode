# M0.30.r02: 121 option IDs

**Принято в попытке2/14**, осталось12попыток. Механическая сверка PASS14checks/657refs; публичная QA PASS (10выбранных примеров); ревью CLEAR.
121ID=93flags+28arguments, семь типовых семейств. Шесть globals отдельно.
76r04+44ранних остатка+1debug-path принятый параметр имеют прямые ссылки.
Старые поля matrix для upgrade method/debug paths оставлены историческими;
новые исполнения Original не требуются. Попытка1 остановлена на неверном
требовании Boolean accepted; точный status=accepted учтён в попытке2.

Кандидат: [catalog2](evidence/rust-m0r1-option-reconciliation/catalog2.json).
[Проверка](evidence/rust-m0r1-option-reconciliation/mechanical-check2.json).
Параметры не равны целым handlers, K не равен literal/related/composed N.
M0 остаётся29/65, matrix968/1/969; M0.30 partial/platform-blocked.
Следующая задача M0.30.r03 — env/config/channel/global сочетания.

[Публичная QA](evidence/rust-m0r1-option-reconciliation/public-validation2.json),
[ревью](evidence/rust-m0r1-option-reconciliation/review2.json).
Независимая ручная проверка выборочная; полное покрытие ID/ссылок машинное.
