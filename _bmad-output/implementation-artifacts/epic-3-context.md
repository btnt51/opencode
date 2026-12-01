# Epic 3 Context: Автономный запрос от ввода до сохранённого ответа

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Дать пользователю завершённый автономный Rust-путь: отправить prompt, получить потоковый ответ модели, выполнить ограниченный безопасный tool и продолжить генерацию, прервать активную работу, а затем открыть подтверждённую историю после перезапуска. Это первый сквозной пользовательский результат для Rust Session и основа для последующих гарантий очередей и восстановления; успех должен быть доказан на CLI и HTTP/SSE без скрытого запуска TS SessionRunner.

## Stories

- Story 3.1: Перечень экспериментальных операций
- Story 3.2: Durable store и schema version
- Story 3.3: Загрузка unchanged JS plugin
- Story 3.4: Сопоставление операций с M0
- Story 3.5: Atomic write и recovery
- Story 3.6: Ошибка неизвестной schema
- Story 3.7: Plugin transform одного request
- Story 3.8: Граница scope с M6 consumers
- Story 3.9: Reopen подтверждённых записей
- Story 3.10: Выходной request, plugin error и dispose
- Story 3.11: Один writer без TS writer
- Story 3.12: Deterministic safe tool
- Story 3.13: Native protocol text request/response
- Story 3.14: Выполнение и сохранение tool result
- Story 3.15: Ограничения safe tool profile
- Story 3.16: Сопоставление tool frames по ID
- Story 3.17: Сохранение usage
- Story 3.18: Terminal result provider error
- Story 3.19: Cleanup при отмене stream
- Story 3.20: Публичное создание Session
- Story 3.21: Продолжение модели после tool
- Story 3.22: Interrupt provider stream
- Story 3.23: Prompt в истории Session
- Story 3.24: Interrupt safe tool
- Story 3.25: Stream events и terminal state
- Story 3.26: Отсутствие активной owned task после завершения
- Story 3.27: Документированное terminal state ошибки
- Story 3.28: Reopen prompt/ответа
- Story 3.29: Restart после сохранённой истории
- Story 3.30: CLI prompt и success/error
- Story 3.31: Reopen истории и tool results
- Story 3.32: HTTP auth/success/error
- Story 3.33: Отсутствие неявного TS SessionRunner
- Story 3.34: SSE framing/disconnect/cancel
- Story 3.35: Сверка CLI и HTTP
- Story 3.36: Замороженный deterministic M2 corpus
- Story 3.37: Выбор модели для live smoke
- Story 3.38: Live stream smoke
- Story 3.39: Live tool continuation
- Story 3.40: Live cancellation и cleanup
- Story 3.41: Закрытие M2 gate и акт

## Requirements & Constraints

- Сквозной gate — prompt → tool → answer → reopen/restart; покрыть deterministic corpus и отдельно live stream, continuation и cancellation. M2 требует принятого M0 и M1; уже принятые результаты и профили переиспользуются, а не объявляются полной совместимостью.
- Подтверждённая история и результаты tool должны переживать закрытие/повторное открытие изолированного Rust store. Неизвестная или повреждённая schema должна давать явную публичную ошибку; сохранение — атомарное с восстановлением после прерывания.
- Stream, provider/tool ошибки и отмена имеют явные terminal outcomes. При завершении или отмене освобождаются все принадлежащие операции ресурсы; prompt и ответ остаются доступными согласно подтверждённому поведению.
- Поддержать одинаковую операцию через CLI и HTTP/SSE с ожидаемыми auth, success, error, framing и disconnect/cancel поведением. Неподдерживаемые возможности не маскировать успешным ответом.
- Ограниченный safe tool profile не предоставляет shell или произвольную запись. Tool call/result связываются по ID; usage сохраняется.
- Для reference использовать документацию, pinned source, существующие тесты и принятые наблюдения; новый Original запуск нужен лишь для конкретного неразрешённого пробела. Различать контрактные источники и runtime-наблюдения. До live-проверок зафиксировать пригодную недорогую OpenRouter модель и источник/дату; секреты не логировать.

## Technical Decisions

- Rust владеет Session execution и product state; для data profile существует один writer/recovery owner. Bun остаётся JS compatibility runtime, а принятый M1 bridge служит входом для unchanged JS plugin transform/tool. Этот эпик не доказывает полную plugin-совместимость.
- Использовать native model/protocol path с потоковой выдачей и продолжением после tool. Отмена должна распространяться до provider/tool и закрывать принадлежащие ресурсы.
- Rust-сервер принимает команды на `/experimental/m2/command` и публикует события на `/experimental/m2/events`. CLI и HTTP должны демонстрировать тот же подтверждённый результат. Для существующих V2-клиентов действует отдельный объём M6.
- Session execution и store изолированы от скрытого TS SessionRunner. Результат ограничен M2: очереди/steering, durable inbox, Instructions/compaction и полный crash recovery относятся к следующему этапу.

## Cross-Story Dependencies

M2 зависит от M0 и уже принятой M1 readiness. Внутри эпика базовые store/schema и plugin/request path предшествуют native protocol/tool и Session flow; CLI/HTTP/SSE, reopen/restart и cancellation сводятся в deterministic corpus, затем в отдельные live smoke и финальный M2 gate. Следующий M3 зависит от принятого M2; его queue/steer, Steps/Attempts и recovery corpus не закрываются этим эпиком.
