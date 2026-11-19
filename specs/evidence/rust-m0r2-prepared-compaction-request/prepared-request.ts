it.live("PR-PREPARED", () =>
  Effect.gen(function* () {
    const resultPath = process.env.PR_PREPARED_RESULT_PATH
    if (!resultPath) throw new Error("Prepared request result path is unavailable")
    let phase = "fixture"
    let providerEndpoint: string | undefined
    try {
      const fixture = yield* setup({ plugin: false })
      providerEndpoint = fixture.providerEndpoint
      yield* fixture.prompt("PR_REAL_USER")
      yield* fixture.prompt("PR_SYNTHETIC_CONTEXT", true)

      yield* fixture.hooks.register("session", "compaction", (event) =>
        Effect.sync(() => event.messages.push(Message.system("PR_COMPACTION_HOOK"))),
      )
      yield* fixture.hooks.register("session", "model.request", (event) =>
        Effect.sync(() => {
          event.headers["x-pr-boundary"] = "PR_MODEL_HEADER"
        }),
      )

      fixture.state.failure = true
      let executed = 0
      let observation:
        | {
            request: {
              realUserMarker: boolean
              syntheticMarker: boolean
              compactionHookMarker: boolean
              modelHeader: string | undefined
              model: string
              provider: string
              route: string
              baseURL: string | undefined
            }
            retained: { realUserMarker: boolean; syntheticMarker: boolean }
            httpOptionInstalled: boolean
          }
        | undefined

      phase = "register-prepared-input-observer"
      yield* fixture.compaction.transform((editor) => {
        editor.native((input) =>
          Effect.gen(function* () {
            executed++
            const retained = yield* input.retained
            const requestText = JSON.stringify(input.request.messages)
            const retainedText = JSON.stringify(retained)
            const model = input.request.model
            observation = {
              request: {
                realUserMarker: requestText.includes("PR_REAL_USER"),
                syntheticMarker: requestText.includes("PR_SYNTHETIC_CONTEXT"),
                compactionHookMarker: requestText.includes("PR_COMPACTION_HOOK"),
                modelHeader: input.request.http?.headers?.["x-pr-boundary"],
                model: model.id,
                provider: model.provider,
                route: model.route.id,
                baseURL: model.route.endpoint.baseURL,
              },
              retained: {
                realUserMarker: retainedText.includes("PR_REAL_USER"),
                syntheticMarker: retainedText.includes("PR_SYNTHETIC_CONTEXT"),
              },
              httpOptionInstalled: typeof input.options.http === "function",
            }
            return {
              replacement: [Message.assistant("PR_BOUNDARY_WINDOW")],
              usage: new Usage({ nonCachedInputTokens: 20, outputTokens: 4 }),
            }
          }),
        )
      })

      phase = "compact-prepared-request"
      const outcome = yield* fixture.compact
      expect(outcome).toEqual({ status: "completed" })
      expect(executed).toBe(1)
      const expectedRoute = {
        model: fixture.model.model.id,
        provider: fixture.model.model.provider,
        route: fixture.model.model.route.id,
        baseURL: fixture.model.model.route.endpoint.baseURL,
      }
      expect(observation).toBeDefined()
      if (!observation) throw new Error("Native compaction input was not captured")
      expect(observation.request).toEqual({
        realUserMarker: true,
        syntheticMarker: true,
        compactionHookMarker: true,
        modelHeader: "PR_MODEL_HEADER",
        ...expectedRoute,
      })
      expect(observation.retained).toEqual({ realUserMarker: true, syntheticMarker: false })
      expect(observation.httpOptionInstalled).toBe(true)

      const checkpoint = yield* fixture.checkpoint
      expect(SessionProviderContext.decode(checkpoint)).toEqual([Message.assistant("PR_BOUNDARY_WINDOW")])
      expect(fixture.state.calls).toBe(0)

      yield* Effect.promise(() =>
        Bun.write(
          resultPath,
          JSON.stringify(
            {
              schemaVersion: 1,
              task: "M0.47.r02",
              caseID: "PR-PREPARED",
              status: "passed",
              modelRoute: observation.request,
              retained: observation.retained,
              httpOptionInstalled: observation.httpOptionInstalled,
              hookMarker: "PR_COMPACTION_HOOK",
              strategyExecutions: executed,
              outcome: outcome.status,
              replacement: "PR_BOUNDARY_WINDOW",
              providerRequestCount: fixture.state.calls,
              providerEndpoint,
            },
            null,
            2,
          ) + "\n",
        ),
      )
    } catch {
      yield* Effect.promise(() =>
        Bun.write(
          resultPath,
          JSON.stringify({
            schemaVersion: 1,
            task: "M0.47.r02",
            caseID: "PR-PREPARED",
            status: "failed",
            failedPhase: phase,
            failure: `${phase} assertion failed`,
            providerEndpoint,
          }) + "\n",
        ),
      )
      throw new Error(`PR-PREPARED failed at ${phase}`)
    }
  }),
)
