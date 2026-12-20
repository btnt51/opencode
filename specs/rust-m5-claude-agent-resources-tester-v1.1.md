# Claude Agent · resources · публичные проверки v1.1

Дополнение CR03 к v1.0 в той же роли. Контракт сохраняется. После успешного release вызов stream.start с корректным V3 prompt и освобождённым handle возвращает ok:false и error.code INVALID_HANDLE без нового потока или запуска executable. Тот же запрос с prompt:42 даёт INVALID_REQUEST.

Прочитать specs/rust-m5-claude-agent-resources-tester-v1.0.md. Сохранить проверку V3 prompt с освобождённым handle. Проверить также неверный формат и отсутствие запуска или нового потока, используя свободные ID запросов. Пример корректного формата
{"id":11,"op":"stream.start","handle":"RELEASED_HANDLE","prompt":[{"role":"user","content":[{"type":"text","text":"Hello"}]}],"maxTokens":512,"timeoutMs":45000}
