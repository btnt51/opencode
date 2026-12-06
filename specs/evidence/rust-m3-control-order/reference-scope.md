# Эталон 4-068

В закреплённом OpenCode 2.3.2 (`0cb1d0f04eade50562487292f53f5146cb07734d`) функции `promote`, `pendingSteers`, `beforeControl` и `firstQueued` в `packages/core/src/session/inbox.ts` задают порядок выдачи. Steers сохраняют порядок до следующего управляющего запроса. При отсутствии steers в точке простоя доставляется один queued item, затем доступность входов определяется снова.

В M0.44.r07 сохранены наблюдения SO-QUEUE-PARK, SO-STEER-ORDER, SO-IDLE, SO-QUEUED-COMPACT и SO-NEXT-QUEUE. 4-060 и 4-065 закрепили наблюдения реального переноса, сжатия, отказа и отмены. Сквозные случаи 4-068 используют эти операции вместе и проверяют фактические запросы модели и журнал после повторного открытия. [Наблюдения Original](../../rust-m0r7-boundary-order-qualification.json) · [Акт переноса](../rust-m3-session-move/act.json) · [Акт ручного сжатия](../rust-m3-compaction-control/act.json).
