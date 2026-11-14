# M0.29.r05 — профиль правил CLI options принят

Принято на попытке1/14: полная независимая проверка ORP01–05 PASS, ревью CLEAR.
Матрица967/2/969, M028/65; родитель M0.29 пока partial.

[Corpus](evidence/rust-m0r1-option-rules-profile/corpus1.json) содержит16 групп
контрастов и127 логических строк:121local parameter/6globals. Print-logs объявлен
приложением и рекламируется framework, но остаётся одной настройкой.

Для каждой строки разрешены inheritance/negation/defaults/cardinality/errors
через собственный принятый акт и общие контракты с явными N/A. Корневые локальные
флаги, одноимённые параметры детей и globals разделены. Наблюдения сохранены в
[public evidence](evidence/rust-m0r1-option-rules-profile/public-evidence1.json);
новых вызовов Original нет. Ожидания parser-only (100/101, повторы, false action
flags) отмечены как К, а не новые исполнения/эффекты.

После PASS/CLEAR изменена ровно одна строка:profile:option-rules. Остались
connections/M0.29 и platforms/M0.36; M0.29 partial и M028/65 сохранены.
Следующий дочерний ID — M0.29.r06 (профиль подключений).
[Акт](rust-m0r1-option-rules-profile-qualification.json) — текущая запись приёмки.
