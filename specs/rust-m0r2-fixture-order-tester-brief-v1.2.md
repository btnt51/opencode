# Публичное наблюдение журнала · v1.2

EO05/EO06. Работать только с public runtime binding и derivative case,
opaque DB/binary bytes и собственным тестом. Сначала план. Запуск
происходит в отдельной сети только с loopback, по команде координатора.

На первой загрузке производной копии проверить публичный статус
`GET /api/experimental/migration/v1` до completed, статус 200 сессии
`GET /api/session/ses_sf_v2` и конечный SSE
`GET /api/experimental/session/ses_sf_v2/log?follow=false`.
В журнале ожидается только `log.synced` с aggregateID ses_sf_v2, seq 4.
Закрыть stdin, дождаться exit 0 и точного ECONNREFUSED.

В остановленной SQLite копии проверить watermark этого агрегата 4.
Вставить только утверждённые строки seq 4, затем seq 3, с
проверкой SQLite quick_check и foreign_key_check. Второй запуск
читающей копии на том же baseline возвращает события seq 3,4 и
тот же marker. С `after=3&follow=false` возвращаются событие 4 и
marker. Полные ожидаемые объекты лежат в runtime binding.
Оба запуска требуют EOF exit 0, reap и закрытый порт.
Подтвердить хеш исходного файла и убранный рабочий корень.
