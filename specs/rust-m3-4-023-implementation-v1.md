# 4-023 / M3.02.r02 v1 — повторный приём после доставки

DP-R01. Для того же Session/ID/type доставленный User сохраняет первоначальный content/metadata/time, retry с новыми данными не создаёт новый inbox item. DP-R02. Повтор восстанавливается из projected User при отсутствии retained enqueue history. DP-R03. Cross-session/type ID conflicts сохраняются; лишнего provider execution нет. Исходная delivery не обязана восстанавливаться из данных User, если она не хранится в этой projection.

Принятый M0.44.r04 содержит прямые observed probes, 4-014 и 4-038 отдельно доказывают другие случаи. Использовать настоящий совместимый профиль и независимо зафиксировать наличие User и отсутствие соответствующего enqueue event. Операции только на синтетическом профиле. Предпочтителен нормальный upgrade из прежнего бинарника. Не добавлять публичный prune/debug API ради теста. Будущие правки только там, где необходимы: agent/execution.rs, agent/projection.rs, session_storage.rs, tui_api.rs.
