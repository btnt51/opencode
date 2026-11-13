# M0.29.c — явный login-U принят

[Акт](rust-m0r1-auth-route-login-u-qualification.json): попытка **1/14**, публичная
проверка **23/23 PASS**, ревью **CLEAR**. Один target Original, три owned-сервера
подготовки; повторов target не было.

Команда с --server U и --standalone=false выполнена при окружении V с обеими
объявленными переменными пароля. Реальный endpoint — U: там добавлены OAuth
credential и marker {"v":"x"}. Existing U accounts/order/env/sentinel и все
аккаунты V/private сохранены;35защищённых файлов сохранены побайтово.
17/17наблюдавшихся процессов завершены,6портов свободны, временный корень удалён.

Закрыты auth-login-connection-explicit-false и auth-login-connection-negated.
Второй покрыт установленной эквивалентностью ветви явного URL; отдельный запуск
negated не заявляется. Frozen inputs и принятый login-V сохранены.

Остаток Q-route: **9случаев,7групп**. Следующий — login-private.
Матрица **877/92/969**, M0 — **28/65**. Параметры/профили/родитель здесь не повышаются.
