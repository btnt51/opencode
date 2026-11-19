# Публичный тест успешных plugin вызовов · v1.0

US01–US06. Сначала план и конкретный approved runtime binding.
Читать только public data и hash/copy opaque fixture bytes.

Первый набор охватывает два неизменённых fixture модуля.
Promise импортирует Plugin и Rpc из @opencode/plugin. Effect
импортирует Plugin и Rpc из @opencode/plugin/effect. Создать
соответствующий публичный SDK и зарегистрировать неизменённый
экспорт. Вызвать fixture.m1c.legacy.echo в созданной для случая
директории с {"text":"hi"} и получить тот же JSON. Закрыть
scope и прочитать cleanup-marker со значением done.
Хеши всех fixture bytes должны совпасть до и после.

Результат относится к exact IDs из binding и не принимает всю
стори. Публичные runtime receipts включают actual exit, пределы,
reap, неизменность fixture bytes и очистку рабочего корня.
