import { expect } from "bun:test"
import { Cause, Effect, Schema } from "effect"
import { Rpc } from "@opencode/schema/rpc"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginHooks } from "@opencode/core/plugin/hooks"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Session } from "@opencode/core/session"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"
import { testEffect } from "../../../packages/core/test/lib/effect"

const test = testEffect(PluginTestLayer).live
const id = "fixture.sc"
const model = { providerID: "sc-provider", id: "sc-model" }

test("Effect session admission and callback results", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, id)
    const sessions = yield* Session.Service
    const hooks = yield* PluginHooks.Service
    const failures: string[] = []

    const scenario = (name: string, body: Effect.Effect<void, unknown>) =>
      body.pipe(
        Effect.catchCause((cause) => Effect.sync(() => failures.push(`${name}: ${Cause.pretty(cause).split("\n")[0]}`))),
      )
    const create = () => ctx.session.create({ title: "SC session" })

    yield* scenario(
      "session update and selection readback",
      Effect.gen(function* () {
        const session = yield* create()
        yield* ctx.session.update({ sessionID: session.id, title: "SC renamed", metadata: { fixture: "sc" } })
        const selected = yield* ctx.session.get({ sessionID: session.id })
        expect(selected.title).toBe("SC renamed")
        expect(selected.metadata.fixture).toBe("sc")
        yield* ctx.session.switchAgent({ sessionID: session.id, agent: "sc-agent" })
        yield* ctx.session.switchModel({ sessionID: session.id, model })
        const switched = yield* ctx.session.get({ sessionID: session.id })
        expect(switched.agent).toBe("sc-agent")
        expect(switched.model.providerID).toBe(model.providerID)
        expect(switched.model.id).toBe(model.id)
      }),
    )

    yield* scenario(
      "pristine context, idle wait, and idle interrupt",
      Effect.gen(function* () {
        const session = yield* create()
        expect(yield* ctx.session.context({ sessionID: session.id })).toEqual([])
        yield* ctx.session.wait({ sessionID: session.id })
        expect(yield* ctx.session.interrupt({ sessionID: session.id, resume: false })).toEqual({ interrupted: false })
      }),
    )

    yield* scenario(
      "queued user admission and durable inbox readback",
      Effect.gen(function* () {
        const session = yield* create()
        const messageID = `msg_sc_user_${crypto.randomUUID()}`
        const admitted = yield* ctx.session.prompt({
          sessionID: session.id,
          id: messageID,
          text: "SC user payload",
          metadata: { fixture: "sc-user" },
          delivery: "queue",
          resume: false,
        })
        expect(admitted.id).toBe(messageID)
        expect(admitted.sessionID).toBe(session.id)
        expect(admitted.type).toBe("user")
        expect(admitted.delivery).toBe("queue")
        expect(admitted.payload.text).toBe("SC user payload")
        expect(admitted.payload.metadata?.fixture).toBe("sc-user")
        const inbox = yield* sessions.inbox(session.id)
        expect(inbox).toContainEqual(
          expect.objectContaining({
            id: messageID,
            sessionID: session.id,
            type: "user",
            delivery: "queue",
            payload: expect.objectContaining({ text: "SC user payload", metadata: { fixture: "sc-user" } }),
          }),
        )
      }),
    )

    yield* scenario(
      "queued synthetic admission and durable inbox readback",
      Effect.gen(function* () {
        const session = yield* create()
        const messageID = `msg_sc_synthetic_${crypto.randomUUID()}`
        const admitted = yield* ctx.session.synthetic({
          sessionID: session.id,
          id: messageID,
          text: "SC synthetic payload",
          description: "SC synthetic description",
          metadata: { fixture: "sc-synthetic" },
          delivery: "queue",
          resume: false,
        })
        expect(admitted.id).toBe(messageID)
        expect(admitted.sessionID).toBe(session.id)
        expect(admitted.type).toBe("synthetic")
        expect(admitted.delivery).toBe("queue")
        expect(admitted.payload.text).toBe("SC synthetic payload")
        expect(admitted.payload.description).toBe("SC synthetic description")
        expect(admitted.payload.metadata?.fixture).toBe("sc-synthetic")
        const inbox = yield* sessions.inbox(session.id)
        expect(inbox).toContainEqual(
          expect.objectContaining({
            id: messageID,
            sessionID: session.id,
            type: "synthetic",
            delivery: "queue",
            payload: expect.objectContaining({
              text: "SC synthetic payload",
              description: "SC synthetic description",
              metadata: { fixture: "sc-synthetic" },
            }),
          }),
        )
      }),
    )

    yield* scenario(
      "local RPC registration and result",
      Effect.gen(function* () {
        const definition = Rpc.define({
          id,
          methods: {
            echo: {
              input: Schema.Struct({ text: Schema.String }),
              output: Schema.Struct({ text: Schema.String }),
            },
          },
          events: {},
        })
        const registration = yield* ctx.rpc.register(definition, {
          echo: (input) => Effect.sync(() => {
            expect(input).toEqual({ text: "SC RPC" })
            return { text: input.text }
          }),
        })
        expect(yield* ctx.rpc(definition).echo({ text: "SC RPC" })).toEqual({ text: "SC RPC" })
        yield* registration.dispose
      }),
    )

    yield* scenario(
      "shell hook callback result and disposal",
      Effect.gen(function* () {
        const registration = yield* ctx.shell.hook("create.before", (event) =>
          Effect.sync(() => {
            event.command = `${event.command} after`
            event.env.SC = "registered"
          }),
        )
        const event = { command: "before", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        const result = yield* hooks.trigger("shell", "create.before", event)
        expect(result.command).toBe("before after")
        expect(result.env.SC).toBe("registered")
        yield* registration.dispose
        const fresh = { command: "fresh", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        const expectedFresh = { command: "fresh", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        const unchanged = yield* hooks.trigger("shell", "create.before", fresh)
        expect(unchanged).toEqual(expectedFresh)
      }),
    )

    if (failures.length > 0) return yield* Effect.fail(new Error(failures.join("; ")))
  }))

test("Promise session admission and callback results", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const effectContext = yield* PluginHost.make(plugins, id)
    const sessions = yield* Session.Service
    const hooks = yield* PluginHooks.Service
    const environment = yield* Effect.context()
    const runWithEnvironment = Effect.runPromiseWith(environment)
    const failures: string[] = []
    const scenario = (name: string, body: Effect.Effect<void, unknown>) =>
      body.pipe(
        Effect.catchCause((cause) => Effect.sync(() => failures.push(`${name}: ${Cause.pretty(cause).split("\n")[0]}`))),
      )

    yield* scenario(
      "session update and selection readback",
      Effect.gen(function* () {
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const session = await ctx.session.create({ title: "SC session" })
          await ctx.session.update({ sessionID: session.id, title: "SC renamed", metadata: { fixture: "sc" } })
          const selected = await ctx.session.get({ sessionID: session.id })
          expect(selected.title).toBe("SC renamed")
          expect(selected.metadata.fixture).toBe("sc")
          await ctx.session.switchAgent({ sessionID: session.id, agent: "sc-agent" })
          await ctx.session.switchModel({ sessionID: session.id, model })
          const switched = await ctx.session.get({ sessionID: session.id })
          expect(switched.agent).toBe("sc-agent")
          expect(switched.model.providerID).toBe(model.providerID)
          expect(switched.model.id).toBe(model.id)
        } }).effect(effectContext)
      }),
    )

    yield* scenario(
      "pristine context, idle wait, and idle interrupt",
      Effect.gen(function* () {
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const session = await ctx.session.create({ title: "SC session" })
          expect(await ctx.session.context({ sessionID: session.id })).toEqual([])
          await ctx.session.wait({ sessionID: session.id })
          expect(await ctx.session.interrupt({ sessionID: session.id, resume: false })).toEqual({ interrupted: false })
        } }).effect(effectContext)
      }),
    )

    yield* scenario(
      "queued user admission and durable inbox readback",
      Effect.gen(function* () {
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const session = await ctx.session.create({ title: "SC session" })
          const messageID = `msg_sc_user_${crypto.randomUUID()}`
          const admitted = await ctx.session.prompt({
            sessionID: session.id,
            id: messageID,
            text: "SC user payload",
            metadata: { fixture: "sc-user" },
            delivery: "queue",
            resume: false,
          })
          expect(admitted.id).toBe(messageID)
          expect(admitted.sessionID).toBe(session.id)
          expect(admitted.type).toBe("user")
          expect(admitted.delivery).toBe("queue")
          expect(admitted.payload.text).toBe("SC user payload")
          expect(admitted.payload.metadata?.fixture).toBe("sc-user")
          expect(await runWithEnvironment(sessions.inbox(session.id))).toContainEqual(
            expect.objectContaining({
              id: messageID,
              sessionID: session.id,
              type: "user",
              delivery: "queue",
              payload: expect.objectContaining({ text: "SC user payload", metadata: { fixture: "sc-user" } }),
            }),
          )
        } }).effect(effectContext)
      }),
    )

    yield* scenario(
      "queued synthetic admission and durable inbox readback",
      Effect.gen(function* () {
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const session = await ctx.session.create({ title: "SC session" })
          const messageID = `msg_sc_synthetic_${crypto.randomUUID()}`
          const admitted = await ctx.session.synthetic({
            sessionID: session.id,
            id: messageID,
            text: "SC synthetic payload",
            description: "SC synthetic description",
            metadata: { fixture: "sc-synthetic" },
            delivery: "queue",
            resume: false,
          })
          expect(admitted.id).toBe(messageID)
          expect(admitted.sessionID).toBe(session.id)
          expect(admitted.type).toBe("synthetic")
          expect(admitted.delivery).toBe("queue")
          expect(admitted.payload.text).toBe("SC synthetic payload")
          expect(admitted.payload.description).toBe("SC synthetic description")
          expect(admitted.payload.metadata?.fixture).toBe("sc-synthetic")
          expect(await runWithEnvironment(sessions.inbox(session.id))).toContainEqual(
            expect.objectContaining({
              id: messageID,
              sessionID: session.id,
              type: "synthetic",
              delivery: "queue",
              payload: expect.objectContaining({
                text: "SC synthetic payload",
                description: "SC synthetic description",
                metadata: { fixture: "sc-synthetic" },
              }),
            }),
          )
        } }).effect(effectContext)
      }),
    )

    yield* scenario(
      "local RPC registration and result",
      Effect.gen(function* () {
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const definition = Rpc.define({
            id,
            methods: {
              echo: {
                input: Schema.Struct({ text: Schema.String }),
                output: Schema.Struct({ text: Schema.String }),
              },
            },
            events: {},
          })
          const received: string[] = []
          const registration = await ctx.rpc.register(definition, {
            echo: async (input) => {
              received.push(input.text)
              return { text: input.text }
            },
          })
          expect(await ctx.rpc(definition).echo({ text: "SC RPC" })).toEqual({ text: "SC RPC" })
          expect(received).toEqual(["SC RPC"])
          await registration.dispose()
        } }).effect(effectContext)
      }),
    )

    yield* scenario(
      "shell hook callback result and disposal",
      Effect.gen(function* () {
        const event = { command: "before", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        const fresh = { command: "fresh", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        const expectedFresh = { command: "fresh", cwd: process.cwd(), timeout: 1000, shell: "/bin/sh", env: {} }
        yield* PluginPromise.fromPromise({ id, async setup(ctx) {
          const registration = await ctx.shell.hook("create.before", async (input) => {
            input.command = `${input.command} after`
            input.env.SC = "registered"
          })
          expect(await runWithEnvironment(hooks.trigger("shell", "create.before", event))).toEqual({
            command: "before after",
            cwd: process.cwd(),
            timeout: 1000,
            shell: "/bin/sh",
            env: { SC: "registered" },
          })
          await registration.dispose()
          expect(await runWithEnvironment(hooks.trigger("shell", "create.before", fresh))).toEqual(expectedFresh)
        } }).effect(effectContext)
      }),
    )

    if (failures.length > 0) return yield* Effect.fail(new Error(failures.join("; ")))
  }))
