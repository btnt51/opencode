# Первое получение Bedrock/Mantle credentials — принято

История `1-003`, задача `M0.32.r02.GAP-IAM` принята на попытке **5/14**.
[Акт приёмки](rust-m0r2-iam-qualification.json). Неуспешные попытки сохранены;
бюджет не сброшен, осталось 9 попыток.

Native-прогон4 дал **16/16 исходов: 12 подписаний, 4 ошибки авторизации**, 13 запросов
к собственному ECS endpoint, 0 модельных запросов. Bedrock и Mantle проверены со
static/session, environment, named profile, ECS, пустой цепочкой и invalid ECS;
Mantle chat дополнительно наблюдал static и ECS. Проверены выбранные key/session,
регион/service scope, конверт подписи и точные публичные ошибки. Штатные SDK retries
invalid ECS входят в одну acquisition operation, а не повторяют задачу.

Прогон занял 29,381 с; максимальное закрытие scope — 2 мс по epoch-ms markers. Все 16 дочерних
процессов и remover завершены, roots удалены, реальный TCP ECONNREFUSED подтверждён
после остановки слушателей. Private namespaces и loopback проверены до target;
пользовательские AWS inputs, cloud/model calls не использовались.

Ревью4 выявило обход cleanup при setup write failure и недостаточное ограничение
route destinations. Исправления проверены тремя регрессиями5: реальная файловая
коллизия без SDK child, удаление root при prior cleanup failure, positive/negative
route records. Readiness5 и root `bun run check` прошли; 35 workspace typechecks
использовали кэш. Строгая проверка3 переиспользована по точным хэшам typed inputs.
[Affected review5](evidence/rust-m0r2-iam-resolution/review5.json) — CLEAR.

Runtime4 сохранён под исходным номером. В исправленном setup те же owned файлы
находятся в root/inputs; это явно заданная композиция source-контракта с прежним
наблюдением, а не новый SDK-прогон. Forced signal/timeout paths проверены статически;
normal/typed-error cleanup наблюдался, setup/prior-error — реальными filesystem tests.

Полная SigV4 parity, remote AWS validity, весь credential/platform corpus и lifecycle
не заявляются. Прежние DIRECT bearer observations переиспользованы. Весь r02/M0.32
не принят; M0 30/65, родители 43/58/92, CLI 968/1/969 не повышаются от leaf.
Эпик продолжается: **3/174**, следующая история — `1-004`, локальное обнаружение моделей.
