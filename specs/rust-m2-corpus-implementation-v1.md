# Финальный corpus и живая квалификация

Версия CST 1.0, истории 3-036–041. Каждая выполняется после собственных принятых зависимостей.

- CST01. Создать specs/rust-m2-corpus.json. Охватить все 3-001–035 из epic-3-execution.json. Для каждой привязки указать case, версии, вход, ожидаемое наблюдение, акт и SHA-256, ссылку на точную команду воспроизведения. Общие случаи выполняются один раз. Использовать принятые inventory/map, store/schema/crash/reopen/ownership, native agent+HTTP, request transform, durable usage, safe JS tool cancellation и совместимость.
- CST02. Один committed revision, бинарный SHA-256 и входы JS host для детерминированных повторов и трёх live-фаз. Сохранять исходные версии прежних актов.
- CST03. Повторить mechanical inventory/map и подходящие публичные проверки store/reopen, request transforms, usage, paired prompt→tool→answer→reopen, отмены провайдера и инструмента, M1C/M3D. Указывать идентичные inputs или проверенное отсутствие влияния при переиспользовании. Существующий Original повторять только для конкретного пробела.
- CST04. После приёмки corpus выбрать на текущий момент минимально дорогую пригодную платную OpenRouter text/tool модель по M2C policy. Не сохранять ключ. Зафиксировать источник, время, модель и цены.
- CST05. Один bounded live profile с лимитом четыре inference-запроса. Stream: none/max1, delta→completion→persisted text. Tool: echo-once/max2, JS:M2C_TOOL_OK, linked tool result и assistant continuation. Cancel: none/max1, delta→interrupt/user→durable outcome, локальная очистка. Остановить профиль при первой неуспешной фазе, без автоматического retry, diagnostic или fallback. Catalog GET не считается inference. Неизвестный count сохраняется как unknown.
- CST06. Один кандидат для итоговых доказательств, обязательных проверок и независимого review. Отдельный акт M2.11 для Linux ARM64. Сохранить правдивые статусы исторических отчётов и исходный флаг full_m2_qualified самого harness. Не переносить M6-проверки.

Автор документа владеет только corpus manifest. Координатор сохраняет evidence, ledger и итоговый акт; владельцы production и tests работают только в своих путях.
