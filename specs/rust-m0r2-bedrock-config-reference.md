# Amazon Bedrock: конфигурационный эталон

[Таблица конфигурационного контракта](evidence/rust-m0r2-bedrock-config/reference2.json)
закрепляет поля/типы, регион/endpoint, direct Config и Settings whitelist, auth/timing,
Bedrock Core plugin и legacy/native conversion. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Mantle — отдельный профиль.

Settings использует явный whitelist: topP становится generation.topP, headers/body
копируются, вложенные defaults и прочие route-control ключи отбрасываются. Direct
Config имеет другие правила rest; provider/metadata/endpoint/auth контролирует Bedrock.
Регион и bearer выбираются при конфигурировании; загрузка credentials и подписание
отложены. Создание нового default-chain factory на запрос — контракт исходников,
не наблюдение ротации. Пустой bearer не переключается на SigV4.

Legacy/native projections различают decoder, connection transformation, model-specific
Converse body и final target/variant overlay. Сгенерированный body заменяет extraBody,
затем существующий target.body имеет приоритет. Активация описана только на этапе
Bedrock plugin; она не доказывает итоговую доступность провайдера.

Общие shapes и Core config/model/template правила переиспользуются по точным ссылкам
из принятого Alibaba-профиля; provider-specific поведение заново связано с Bedrock.
[Проверки](evidence/rust-m0r2-bedrock-config/checks2.json) подтверждают идентичность,
field sets и source anchors; семантика требует независимого ревью.

Все новые результаты — К. Модули, config/effects, credentials, реальные переменные
окружения, AWS/сеть/модели и существующие тесты не исполнялись. Тесты служат только
ожиданиями. [Итоговый акт](rust-m0r2-bedrock-config-qualification.json) определяет
приёмку. Auth lifecycle, catalog/model selection, wire/runtime, остальные provider
профили и весь M0.32 остаются открытыми. M0 30/65; родители43/58/92; matrix968/1/969.
