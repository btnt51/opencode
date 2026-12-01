# 4-014 / M3.02.r01, первый pending user item, v1.1

Вход — принятый M3.01. PW-R01 при том же Session/item ID повтор сохраняет первый payload, включая metadata, ID, created time и delivery. PW-R02 retry имеет собственную correlation и возвращает успех без второй admission, сообщения и исполнения от изменённого resume. PW-R03 отдельный явный resume доставляет исходный текст ровно один раз.

К 2.3.2 ec718a9f9e: POST /api/session/:sid/prompt в packages/protocol/src/groups/session.ts принимает optional metadata (Record<string,unknown> из packages/schema/src/session-inbox.ts), server handler передаёт metadata в Session.prompt. Reconcile возвращает pending item до подготовки заменяющего payload. Н — specs/rust-m0r4-first-admission-qualification.json, FI-U-PENDING на историческом 3c50f3a2c; receipt наблюдал advisory wake, не execution resume. Native inert retry имеет отдельный контракт M3C.

Обеспечить authoritative сохранение metadata через существующий V2 ingress, возврат через admission и inbox, игнорирование valid replacement metadata на pending retry. При отсутствии поля сохранить отсутствие. Ограничить записи continuation-worktree rust/cli/src/tui_api.rs, rust/cli/src/agent/execution.rs и узкими связанными Rust readbacks, если нужно. Внешний native JSONL формат расширять не требуется. На входе сохранить проверку схемы metadata. Отдельных endpoints/flags не нужно.

Сценарии и проверки в отдельном публичном брифе. Source review для authoritative persistence, квалификация выбранной сборки и affected regression обязательны. Область — pending user. Delivered retries, synthetic/conflicts, attachments и crash имеют отдельные требования.
