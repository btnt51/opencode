# AssemblyAI и Azure: конфигурационный эталон

[Два самостоятельных source-профиля](evidence/rust-m0r2-assembly-azure-config/reference1.json),
с отдельными budgets/cards/verdicts. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

AssemblyAI — queued transcription; Settings/LLM-model/generation defaults не объявлены.
Config читает только пять именованных полей. Пустая base сохраняется до последующего
HTTP исполнения. Auth — lazy raw authorization, с ASSEMBLYAI_API_KEY fallback.
Request transcription options описаны отдельно от конфигурации модели.

Azure Config и Settings требуют resourceName или baseURL. Configure требует аргумент;
ошибка отсутствующего location в Settings отличается от untyped Config/model selection.
Responses и Chat — отдельные маршруты. Endpoint зависит от deployment flag, host и
queryParams; явная пустая base с deployment даёт relative descriptor, не успешный запрос.
Config defaults накладываются после endpoint/auth; Settings rest идёт в providerOptions.
Auth удаляет authorization и выбирает lazy api-key fallback.

Plugin default-WebSocket predicate и фактическая route channel capability различаются:
query version может разделить их в обе стороны. Отдельные карточки фиксируют пять
границ и сохранение explicit http. Entra CLI lifecycle/hooks не квалифицированы.
Общие Generation/HTTP/OpenAI types и Core merge доказательства переиспользуются строго
в обозначенных границах; media facade не получает несуществующую LLM интеграцию.

[Механические проверки](evidence/rust-m0r2-assembly-azure-config/checks1.json) дополняются
независимыми documentary QA и semantic source review. Новых запусков приложения,
модулей/config/effects/env/credentials/network/models/tests нет. Все новые результаты К.
[Итоговый акт](rust-m0r2-assembly-azure-config-qualification.json) содержит отдельные
вердикты. Auth lifecycle/catalog/wire/media/runtime и весь r01/M0.32 остаются открыты.
