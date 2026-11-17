# Первичное обнаружение локальных моделей — принято

История `1-004`, задача `M0.32.r02.GAP-LOCAL` принята на попытке **6/14**.
[Акт приёмки](rust-m0r2-local-discovery-qualification.json). Осталось 8 попыток;
неуспешные попытки и их исходные данные сохранены без сброса бюджета.

Четыре свежих настоящих ServerProcess проверили LMStudio, Ollama и vLLM:
success, empty, HTTP failure и decode/show failure. Зафиксированы **17 first-cycle
запросов**, точные paths/methods/body, отсутствие Authorization и три собственных
model/provider pairs в успешном случае. Для остальных сохранены отрицательные
снимки через 1/2/3 секунды. Три provider GET200 и полные ответы также сохранены.
Это ограниченное окно наблюдения; полный каталог, periodic refresh и постоянная
отрицательная availability остаются за другими задачами.

Runtime6 занял **41,53 с**, максимальное закрытие scope — **311 мс**. Все восемь
TCP-проб дали ECONNREFUSED после закрытия scope и остановки fixture. Сохранены
PID, exit/reap, timestamps, отдельные ошибки и правильный порядок copy/removal;
все четыре roots удалены. Private namespaces и loopback подтверждены до target.
Live/elected сервис, пользовательские credentials и inference не использовались.

Новая строгая проверка типов, семь реальных регрессий, шесть readiness stages и
root `bun run check` прошли. Регрессии проверяют настоящую execution boundary:
файловую коллизию, allocation/deadline, одновременные ошибки, SIGTERM/SIGINT и reap.
[Affected review6](evidence/rust-m0r2-local-discovery/review6.json) — CLEAR;
проверены 48 связей хэшей. Хэшированные тесты и passing receipts достаточны для
unit-сценариев; временные unit fixtures после assertions не архивируются отдельно.

Прежний runtime5 сохраняется как отдельное наблюдение wire/availability/scope.
Runtime6 добавляет недостающие stop/TCP/exit/reap факты и не переименовывает прежний
прогон. Неожиданные Core child failure paths проверены по коду; реальные parent
failure/signal paths выполнены регрессиями. Кэши Bun не входят в архив доказательств;
original /tmp captures сохранены, крупные public observations архивированы lossless.

Весь r02/M0.32 не принят. M0 30/65, родители 43/58/92, CLI 968/1/969 сохраняются.
Эпик продолжается: **4/174**, следующая история — `1-005`, initial SDK/provider loading.
