# Публичная проверка состояния исходных фикстур · v1.0

IS01–IS06. Сначала план. Читать только утверждённый manifest и
JSON/Markdown из decode. Исходную БД хешировать и копировать как
непрозрачные байты, читать SQLite только на собственной копии.

- IS01: 117 уникальных случаев, 101/16 исходных результатов.
  Четыре области имеют явную применимость.
- IS02: 55 instruction cases. Числа форм — blob26, state26,
  entry34, checkpoint8, context_epoch21, context_entry5.
  Применимые строки содержат ожидаемые session IDs, JSON и hashes.
- IS03: KV25, writer-compatible20. Два plugin IDs используют
  общий local key, но разные UTF-16 namespaces. Job marker
  ссылается на существующее сообщение той же сессии.
- IS04: 29 timestamps, 20 modern claims, 14 resume counters,
  8 historical suspension и 1 next-import.
- IS05: выполнить переданные операции по порядку на копиях,
  сверить значения, JSON, FK, quick_check, хеши и очистку.
- IS06: 117 из 117 с отдельными результатами. При первом
  обязательном сбое сообщить точный case и проверку.

Никаких запусков приложения на подготовленных SQLite копиях.
Тест запускать из rust/e2e, без остального discovery.
