# M0.29.c — standalone switch-private принят; Q-route закрыт

[Акт](rust-m0r1-auth-route-switch-private-qualification.json): попытка **1/14**,
публичная проверка **23/23 PASS**, ревью **CLEAR**. Один target, четыре сервера подготовки.

Actual private B_ID из API-readback передан standalone-команде. Seed51086 остановлен,
порты освобождены; genuine child выбрал собственный временный endpoint и активировал B.
После завершения child PrivateReadback51086 открыл тот же XDG dataset: B первый,
оба credential сохранили все поля и membership. Env/sentinel и полные U/V projections
сохранены; markers absent,35защищённых файлов сохранены побайтово.19/19процессов
завершены,6портов свободны, временный корень удалён. Public snapshot — identity only.

Закрыт auth-switch-connection-standalone. Текущий индекс разрешает **все80вопросов**:
58контрактов по источникам,8прежних exactreuse,14случаев с новыми наблюдениями
(9actualtarget +5source-equivalent relatedvariants). **Q-route:0вопросов/0групп**.
Frozen v3/прежняя маска72execute не изменены; новые72прогона не требовались.

Следующий результат — проверка покрытия13auth-параметров/40вариантов по stdout,
stderr,exit,value,effects перед отдельной приёмкой. Нулевой остаток вопросов не
повышает параметры автоматически. Матрица **877/92/969**, M0 **28/65**.
