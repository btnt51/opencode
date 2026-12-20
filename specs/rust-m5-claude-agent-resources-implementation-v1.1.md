# Claude Agent · resources · реализация v1.1

Дополнение CR03 к v1.0 в той же роли. Контракт сохраняется. После успешного release вызов stream.start с корректным V3 prompt и освобождённым handle возвращает ok:false и error.code INVALID_HANDLE без нового потока или запуска executable. Тот же запрос с prompt:42 даёт INVALID_REQUEST.

Прочитать specs/rust-m5-claude-agent-resources-implementation-v1.0.md. В продуктовом rust/bridge-host/generation.ts отделить проверку формата запроса от доступности handle. Сохранить приоритет INVALID_REQUEST для отсутствующего или пустого handle, неверных параметров, некорректного prompt. Сохранить ограничения существующих провайдеров, не хранить освобождённые модели для распознавания формата.
