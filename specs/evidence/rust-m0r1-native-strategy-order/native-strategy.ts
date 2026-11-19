it.live("NS-LATER-WINS", () =>
  Effect.gen(function* () {
    const resultPath = process.env.NATIVE_STRATEGY_RESULT_PATH
    if (!resultPath) throw new Error("NS result path is unavailable")
    let phase = "fixture"
    let providerEndpoint: string | undefined
    try {
      const fixture = yield* setup({ plugin: false })
      providerEndpoint = fixture.providerEndpoint
      yield* fixture.prompt("Native strategy precedence")
      fixture.state.failure = true

      let executed = { A: 0, B: 0 }
      phase = "register-A"
      yield* fixture.compaction.transform((editor) => {
        editor.native(() =>
          Effect.sync(() => {
            executed.A++
            return {
              replacement: [Message.assistant("NATIVE_A_WINDOW")],
              usage: new Usage({ nonCachedInputTokens: 20, outputTokens: 4 }),
            }
          }),
        )
      })

      phase = "compact-A"
      const firstOutcome = yield* fixture.compact
      expect(firstOutcome).toEqual({ status: "completed" })
      const firstCheckpoint = yield* fixture.checkpoint
      expect(SessionProviderContext.decode(firstCheckpoint)).toEqual([Message.assistant("NATIVE_A_WINDOW")])
      expect(executed).toEqual({ A: 1, B: 0 })
      expect(fixture.state.calls).toBe(0)
      const firstCheckpointMessage = (yield* SessionHistory.load(fixture.db, fixture.sessionID, "latest"))
        .filter((message) => message.type === "compaction" && message.status === "completed")
        .at(-1)
      expect(firstCheckpointMessage).toBeDefined()
      if (!firstCheckpointMessage || firstCheckpointMessage.type !== "compaction")
        throw new Error("First checkpoint was not persisted")
      const firstRow = yield* fixture.db
        .select()
        .from(SessionMessageTable)
        .where(and(eq(SessionMessageTable.id, firstCheckpointMessage.id), eq(SessionMessageTable.session_id, fixture.sessionID)))
        .get()
        .pipe(Effect.orDie)
      expect(firstRow).toBeDefined()
      if (!firstRow) throw new Error("First checkpoint row was not persisted")
      const firstPersistedCheckpoint = yield* SessionHistory.decodeMessageRow(firstRow)
      if (firstPersistedCheckpoint.type !== "compaction") throw new Error("First persisted row is not a checkpoint")
      expect(firstPersistedCheckpoint.providerContext).toBeDefined()
      if (!firstPersistedCheckpoint.providerContext) throw new Error("First checkpoint context was not persisted")
      expect(SessionProviderContext.decode(firstPersistedCheckpoint.providerContext)).toEqual([
        Message.assistant("NATIVE_A_WINDOW"),
      ])
      const frozenFirstRow = JSON.stringify(firstRow)
      const firstCheckpointHash = new Bun.CryptoHasher("sha256").update(frozenFirstRow).digest("hex")

      phase = "register-B"
      yield* fixture.compaction.transform((editor) => {
        editor.native(() =>
          Effect.sync(() => {
            executed.B++
            return {
              replacement: [Message.assistant("NATIVE_B_WINDOW")],
              usage: new Usage({ nonCachedInputTokens: 20, outputTokens: 4 }),
            }
          }),
        )
      })
      yield* fixture.prompt("Second native strategy request")

      phase = "compact-A-then-B"
      const secondOutcome = yield* fixture.compact
      expect(secondOutcome).toEqual({ status: "completed" })
      const secondCheckpoint = yield* fixture.checkpoint
      expect(SessionProviderContext.decode(secondCheckpoint)).toEqual([Message.assistant("NATIVE_B_WINDOW")])
      expect(executed).toEqual({ A: 1, B: 1 })
      const reloadedFirstRow = yield* fixture.db
        .select()
        .from(SessionMessageTable)
        .where(and(eq(SessionMessageTable.id, firstCheckpointMessage.id), eq(SessionMessageTable.session_id, fixture.sessionID)))
        .get()
        .pipe(Effect.orDie)
      expect(reloadedFirstRow).toBeDefined()
      if (!reloadedFirstRow) throw new Error("First checkpoint row was missing from persisted storage")
      expect(JSON.stringify(reloadedFirstRow)).toBe(frozenFirstRow)
      const reloadedFirstCheckpoint = yield* SessionHistory.decodeMessageRow(reloadedFirstRow)
      if (reloadedFirstCheckpoint.type !== "compaction") throw new Error("Reloaded first row is not a checkpoint")
      expect(reloadedFirstCheckpoint.providerContext).toBeDefined()
      if (!reloadedFirstCheckpoint.providerContext) throw new Error("Reloaded checkpoint context was missing")
      expect(SessionProviderContext.decode(reloadedFirstCheckpoint.providerContext)).toEqual([
        Message.assistant("NATIVE_A_WINDOW"),
      ])
      expect(fixture.state.calls).toBe(0)

      const secondCheckpointString = JSON.stringify(secondCheckpoint)
      const secondCheckpointHash = new Bun.CryptoHasher("sha256").update(secondCheckpointString).digest("hex")
      const result = {
        schemaVersion: 1,
        task: "M0.47.r01",
        caseID: "NS-LATER-WINS",
        status: "passed",
        runtime: { baseline: "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a", bun: Bun.version },
        modelRoute: { provider: fixture.model.model.provider, model: fixture.model.model.id, route: fixture.model.model.route.id },
        registrations: [
          { id: "A", ordinal: 1, registrationCount: 1 },
          { id: "B", ordinal: 2, registrationCount: 2 },
        ],
        phases: [
          {
            id: "A-only",
            status: firstOutcome.status,
            checkpointMessageID: firstCheckpointMessage.id,
            replacement: "NATIVE_A_WINDOW",
            effectExecutions: { A: 1, B: 0 },
            checkpointHash: firstCheckpointHash,
          },
          {
            id: "A-then-B",
            status: secondOutcome.status,
            replacement: "NATIVE_B_WINDOW",
            effectExecutions: { A: 1, B: 1 },
            checkpointHash: secondCheckpointHash,
          },
        ],
        firstCheckpointAfterSecond: {
          unchanged: true,
          messageID: firstCheckpointMessage.id,
          reloadedFromPersistedRow: true,
          sha256: new Bun.CryptoHasher("sha256").update(frozenFirstRow).digest("hex"),
        },
        providerRequestCount: fixture.state.calls,
        providerEndpoint: fixture.providerEndpoint,
      }
      yield* Effect.promise(() => Bun.write(resultPath, JSON.stringify(result, null, 2) + "\n"))
    } catch {
      yield* Effect.promise(() =>
        Bun.write(
          resultPath,
          JSON.stringify({
            schemaVersion: 1,
            task: "M0.47.r01",
            caseID: "NS-LATER-WINS",
            status: "failed",
            failedPhase: phase,
            failure: `${phase} assertion failed`,
            providerEndpoint,
          }) + "\n",
        ),
      )
      throw new Error(`NS-LATER-WINS failed at ${phase}`)
    }
  }),
)
