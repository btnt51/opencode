# M0.29.c — standalone login-private принят

[Акт](rust-m0r1-auth-route-login-private-qualification.json): попытка **2/14**,
публичная проверка **25/25 PASS**, итоговое ревью **CLEAR**.

Один target выполнен в попытке1. Подтверждена последовательность: seed private
остановлен, порты освобождены; настоящий child `serve --stdio --port 0` принимает
login на временном41983; child завершается; PrivateReadback на51006 открывает тот
же dataset и видит новый OAuth credential/marker {"v":"x"}. Endpoint child и
readback различаются. U/V и существующие private accounts/order/env/sentinel
сохранены;35защищённых файлов сохранены побайтово.19/19наблюдавшихся процессов
завершены,6портов свободны, временный корень удалён.

Попытка1 потребовала исправить публикацию: optional processargv включал текст
вспомогательного оператора. В попытке2 опубликованы только identity/state поля,
проверка выполнена в новом контексте. Успешный Original не перезапускался.

Закрыт auth-login-connection-standalone. Все три login route теперь имеют
наблюдения. Остаток Q-route: **8случаев,6групп** logout/switch; следующий logout-V.
Матрица **877/92/969**, M0 **28/65**. Параметры/родитель здесь не повышаются.
