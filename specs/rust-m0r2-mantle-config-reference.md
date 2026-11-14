# Amazon Bedrock Mantle: конфигурационный эталон

[Полный source-контракт](evidence/rust-m0r2-mantle-config/reference1.json) связывает
поля/типы, оба API, модельные defaults, Config/Settings, auth и Core/legacy routing.
Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Namespace Mantle отделён
от Converse, хотя provider ID у них общий: amazon-bedrock.

Native model всегда Responses, включая gpt-oss. Core generic selector отдельно
выбирает Chat по case-sensitive gpt-oss. Explicit wrappers остаются explicit.
У Responses начальные store:false и encrypted include; eligible GPT-5 добавляет
reasoning defaults. Явные providerOptions имеют приоритет, массивы заменяются.
Settings rest попадает только в providerOptions, а direct Config rest применяется
после исходной настройки endpoint/auth и может менять extra descriptor slots.

Общие credential/region/Core/decoder контракты переиспользуются по точным ссылкам
с Mantle-specific service/name/errors/URL. Converse-specific body conversion выключен:
extraBody сохраняется перед target overlay. Flat public module не объявлен Core alias;
это не утверждение о невозможности его импорта через общий loader.

Все новые результаты — К по закреплённым источникам. [Проверки привязок](evidence/rust-m0r2-mantle-config/checks1.json)
не заменяют семантическое ревью. Original, config/effects, callbacks, реальные env/
credentials/AWS/network/model/test/recording не исполнялись. [Акт приёмки](rust-m0r2-mantle-config-qualification.json)
задаёт статус только этого конфигурационного компонента; auth lifecycle/catalog/wire/
runtime и весь M0.32 остаются открытыми. M0 30/65; родители43/58/92; matrix968/1/969.
