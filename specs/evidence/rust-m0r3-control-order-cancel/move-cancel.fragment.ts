  it.effect("cancels a queued move while the source remains available", () =>
    tmpdirScoped().pipe(
      Effect.flatMap((tmp) =>
        Effect.gen(function* () {
          const source = AbsolutePath.make(path.join(tmp.path, "source"))
          const destination = AbsolutePath.make(path.join(tmp.path, "destination"))
          yield* Effect.promise(() => Promise.all([mkdir(source), mkdir(destination)]))
          const session = yield* Session.Service
          const database = yield* Database.Service
          const created = yield* session.create({ location: Location.Ref.make({ directory: source }) })
          const synthetic = yield* session.synthetic({
            sessionID: created.id,
            text: "KEEP_PENDING",
            delivery: "queue",
            resume: false,
          })

          yield* session.move({ sessionID: created.id, directory: destination, delivery: "queue" })

          const before = yield* session.inbox(created.id)
          const move = before.find((item) => item.type === "move")
          if (!move) throw new Error("Queued move was not present in the inbox")
          expect(move.delivery).toBe("queue")
          expect(move.payload.location.directory).toBe(destination)

          yield* session.cancelInbox({ sessionID: created.id, inboxID: move.id })

          const after = yield* session.inbox(created.id)
          const messages = yield* session.context(created.id)
          const location = (yield* session.get(created.id)).location.directory
          const repeated = yield* session.cancelInbox({ sessionID: created.id, inboxID: move.id }).pipe(Effect.flip)
          if (repeated._tag !== "Session.InboxConflictError") throw new Error("Repeated cancellation did not conflict")
          const events = yield* database.db
            .select({ type: EventTable.type, data: EventTable.data })
            .from(EventTable)
            .where(eq(EventTable.aggregate_id, created.id))
            .all()
            .pipe(Effect.orDie)
          const moveEvents = events.filter(
            (event) => event.type === Bus.versionedType(SessionEvent.Moved.type, 1),
          )
          const cancellations = events.filter(
            (event) => event.type === Bus.versionedType(SessionEvent.InboxCancelled.type, 1),
          )
          const directories = yield* Effect.promise(() =>
            Promise.all([readdir(source), readdir(destination)]),
          )

          expect(after).toHaveLength(1)
          expect(after[0]).toMatchObject({
            id: synthetic.id,
            type: "synthetic",
            delivery: "queue",
            payload: { text: "KEEP_PENDING" },
          })
          expect(location).toBe(source)
          expect(messages.some((message) => message.id === move.id)).toBe(false)
          expect(repeated).toMatchObject({
            _tag: "Session.InboxConflictError",
            sessionID: created.id,
            inboxID: move.id,
          })
          expect(moveEvents).toHaveLength(0)
          expect(directories).toEqual([[], []])

          const receipt = {
            caseId: "OC-SAME-SESSION-MOVE-CANCEL",
            status: "passed",
            sessionId: created.id,
            moveId: move.id,
            syntheticId: synthetic.id,
            pendingAfterCancellation: after.map((item) => ({ id: item.id, type: item.type, delivery: item.delivery })),
            projectedMoveCount: messages.filter((message) => message.id === move.id).length,
            sourceDirectoryAfterCancellation: location,
            retainedCancelEvents: cancellations.length,
            moveEventCount: moveEvents.length,
            repeatError: { tag: repeated._tag, sessionID: repeated.sessionID, inboxID: repeated.inboxID },
            existingDirectories: directories.map((entries) => entries.length),
            cleanup: { scopedFixture: "testEffect scope closes after case" },
          }
          yield* Effect.promise(() => Bun.write(Bun.env.OC_RESULT!, JSON.stringify(receipt)))
        }),
      ),
    ),
  )
