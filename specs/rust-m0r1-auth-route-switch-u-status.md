# M0.29.c — явный switch-U принят

[Акт](rust-m0r1-auth-route-switch-u-qualification.json): попытка **1/14**,
публичная проверка **21/21 PASS**, ревью **CLEAR**. Один target, три сервера подготовки.

Actual B_ID из U API-readback передан explicitfalse-команде при окружении V с обеими
объявленными переменными пароля. Выбран U51088: порядок A→B изменился на B→A,
оба credential сохранили все поля при сравнении по ID. Env/sentinel и полные
V/private projections сохранены, всеmarkers absent;35файлов сохранены побайтово.
17/17процессов завершены,6портов свободны, временный корень удалён.

Закрыты auth-switch-connection-explicit-false и auth-switch-connection-negated.
Negated покрыт source-equivalence; отдельного исполнения не заявляется.
Остаток Q-route **1случай/1группа** — switch-private. Матрица **877/92/969**,
M0 **28/65**; параметры и родитель здесь не повышаются.
