  it.effect("keeps the first pending compaction when a supplied key is retried", () =>
    Effect.gen(function* () {
      requests = []
      const service = yield* Session.Service
      const sessionID = SessionSchema.ID.make("ses_cc_pending")
      const pendingID = SessionMessage.ID.make("msg_cc_pending")
      const otherID = SessionMessage.ID.make("msg_cc_other")
      yield* service.create({ id: sessionID, location })

      const first = yield* service.compact({ sessionID, id: pendingID, delivery: "queue" })
      const retried = yield* service.compact({ sessionID, id: pendingID, delivery: "steer" })
      const distinct = yield* service.compact({ sessionID, id: otherID, delivery: "steer" })
      const pending = yield* service.inbox(sessionID)
      const projected = yield* service.context(sessionID)
      const created = DateTime.toEpochMillis(first.time.created)

      expect([first.id, retried.id, distinct.id]).toEqual([pendingID, pendingID, pendingID])
      expect([first.delivery, retried.delivery, distinct.delivery]).toEqual(["queue", "queue", "queue"])
      expect([first, retried, distinct].map((item) => DateTime.toEpochMillis(item.time.created))).toEqual([
        created,
        created,
        created,
      ])
      expect(pending).toMatchObject([
        { id: pendingID, sessionID, type: "compaction", delivery: "queue", time: { created: first.time.created } },
      ])
      expect(pending).toHaveLength(1)
      expect(projected.some((message) => message.id === pendingID)).toBe(false)
      expect(requests).toHaveLength(0)

      const receipt = {
        caseId: "CC-SAME-KEY",
        status: "passed",
        returnedIds: [first.id, retried.id, distinct.id],
        delivery: [first.delivery, retried.delivery, distinct.delivery],
        createdAtEpochMillis: created,
        pendingCount: pending.length,
        projectedCount: projected.filter((message) => message.id === pendingID).length,
        modelRequests: requests.length,
        pending: pending.map((item) => ({
          id: item.id,
          sessionID: item.sessionID,
          type: item.type,
          delivery: item.delivery,
          createdAtEpochMillis: DateTime.toEpochMillis(item.time.created),
        })),
        cleanup: { scopedFixture: "testEffect scope closes after case" },
      }
      yield* Effect.promise(() => Bun.write(Bun.env.CC_RESULT!, JSON.stringify(receipt)))
    }),
  )
