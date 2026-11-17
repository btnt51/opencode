# Первое получение Vertex ADC credentials — принято

История `1-002`, задача `M0.32.r02.GAP-ADC` принята на попытке **7/14**.
[Акт приёмки](rust-m0r2-vertex-adc-qualification.json). Осталось 7 попыток бюджета;
неуспешные попытки 1–6 сохранены без переименования или сброса.

Native-прогон №6 дал **16/16 точных исходов и 9 запросов** к собственным STS/metadata
endpoint. Все 16 receiver остановлены, TCP `ECONNREFUSED` подтверждён. Максимальное
закрытие scope — 1,454 мс, весь прогон — 23,816 с. Namespace и сеть проверены до SDK:
отдельные user/mount/PID/network namespaces, только loopback. Пользовательские
credentials, внешняя сеть и модельные запросы не использовались.

Четыре Vertex facade наблюдались с файловыми credentials и отсутствующим файлом.
Root дополнительно проверен с empty/rejected STS, malformed/unsupported ADC,
metadata token/empty/404 и custom auth. Общие ветви children связываются с точным
shared-helper контрактом и применимым root-наблюдением; буквальное выполнение всех
metadata-ветвей каждого child не заявляется. Прежний DIRECT9 покрывает explicit
tokens, Express и child Auth.none и повторно не исполнялся.

Строгая проверка типов №3 переиспользована для совпадающих hashes runner/package/
tsconfig. Readiness №7, реальная файловая регрессия удаления root при prior cleanup
failure и корневой `bun run check` прошли. Все 35 workspace typecheck задач успешны
с использованием кэша. [Независимое ревью №7](evidence/rust-m0r2-vertex-adc-resolution/review7.json)
завершилось CLEAR после исправления единственного замечания ADC05.

Runtime6 сохраняется под исходным номером. Попытка7 проверяет исправленный Python
finalizer и reuse, не выдаётся за новый native-прогон. Forced signal/timeout ветви
launcher проверены статически; регрессия использует настоящий временный каталог и
ранее установленную cleanup error, без SDK и mocks.

Полная upstream credential-type/platform matrix, platform autodetection, refresh/
lifecycle и весь r02/M0.32 не приняты. M0 **30/65**, родители **43/58/92**, CLI
**968/1/969** не повышаются от leaf. Эпик 1 продолжается: **2/174 истории** приняты;
следующая — `1-003`, первое получение Bedrock/Mantle credentials.
