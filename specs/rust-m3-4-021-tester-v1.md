# 4-021 / M3.19.r01, публичное задание, v1.0

Сначала вернуть план reuse. EF-R01–04 проверяют действительную запись, минимальные данные, отсутствие повторных фактов на no-op и неизменность раннего prefix.

Через V2 принять A text old/metadata {generation:1}, queue/resume false. Повторить pending с заменой text/metadata/delivery/resume, отменить A, повторить DELETE, принять тот же ID с new/{generation:2}, отменить ещё раз. POST /api/session/:sid/prompt и DELETE /api/session/:sid/inbox/:inboxID. Независимые durable receipts coordinator до/после операций должны дать последовательность enqueued(old), cancelled, enqueued(new), cancelled с четырьмя разными event IDs, строго возрастающими seq в Session, допустимы пробелы. Повторный readback ничего не меняет.

Enqueue data ровно {sessionID,inboxID,item:{type:"user",payload:{text,metadata?},delivery}}; cancel data ровно {sessionID,inboxID}. Каждый envelope имеет id,type,created,location и durable:{aggregateID,seq,version}. Метаданные пользователя могут содержать любые JSON-ключи. Не применять структурные ограничения бизнес-события к содержимому metadata. Проверить неизменный prefix при архивировании и при повторениях.

Разрешено переиспользовать принятые публичные receipts 4-001/4-014 и 4-015 при совпадении сборок; одного live SSE недостаточно. UI и другие неустановленные события, replay и построение projections не квалифицируются. При пробеле допустима запись rust/e2e/tests/m3-session-facts/. Только согласованные public test helpers, без чтения production, SQL или introspection; .opencode/skills/unit-tests/SKILL.md до edits. Из rust/ использовать python3 -m unittest discover -s e2e/tests/m3-session-facts -p 'test_*.py' -v, временные профили и bounded cleanup. Вернуть field/prefix comparisons, counts, durations и hashes.
