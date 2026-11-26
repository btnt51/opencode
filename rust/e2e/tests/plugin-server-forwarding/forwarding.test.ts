import { expect } from "bun:test"
import { Effect, Layer } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { makePluginTestLayer } from "../../../packages/core/test/plugin/fixture"
import { Generate } from "@opencode/core/generate"
import { Permission } from "@opencode/core/permission"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Session } from "@opencode/schema/session"

const sessionID = Session.ID.make("ses_sc_fixture")
const requestID = Permission.ID.make("per_sc_fixture")
const pendingRequest = {
  id: requestID,
  sessionID,
  action: "deploy",
  resources: ["fixture"],
}

const textInput = { prompt: "SC prompt" }
const imageInput = { model: { providerID: "sc", id: "image" }, prompt: "SC image", n: 1 }
const decisionsInput = {
  model: { providerID: "sc", id: "decision" },
  input: [{ type: "text", text: "Fixture" }],
  questions: [{ type: "predicate", name: "valid", instructions: "Is fixture valid?" }],
}
const permissionAssertInput = { sessionID, action: "deploy", resources: ["fixture"] }

const generateCalls = {
  text: [] as unknown[],
  image: [] as unknown[],
  decisions: [] as unknown[],
}
const permissionCalls = {
  reply: [] as unknown[],
  assert: [] as unknown[],
}

const generateLayer = Layer.succeed(
  Generate.Service,
  Generate.Service.of({
    text: (input) =>
      Effect.sync(() => {
        generateCalls.text.push(input)
        return "SC generated"
      }),
    image: (input) =>
      Effect.sync(() => {
        generateCalls.image.push(input)
        return { images: [] }
      }),
    decisions: (input) =>
      Effect.sync(() => {
        generateCalls.decisions.push(input)
        return { answers: [{ type: "predicate", name: "valid", probability: 1 }] }
      }),
    video: {
      start: () => Effect.die("unexpected video start"),
      status: () => Effect.die("unexpected video status"),
      result: () => Effect.die("unexpected video result"),
    },
  }),
)

const permissionLayer = Layer.succeed(
  Permission.Service,
  Permission.Service.of({
    close: Effect.void,
    ask: (input) => Effect.succeed({ id: input.id ?? requestID, effect: "ask" }),
    assert: (input) =>
      Effect.sync(() => {
        permissionCalls.assert.push(input)
      }),
    assertNotDenied: () => Effect.void,
    allows: () => Effect.succeed(true),
    reply: (input) =>
      Effect.sync(() => {
        permissionCalls.reply.push(input)
        return undefined
      }),
    get: (id) => Effect.succeed(id === requestID ? pendingRequest : undefined),
    forSession: (id) => Effect.succeed(id === sessionID ? [pendingRequest] : []),
    list: () => Effect.succeed([pendingRequest]),
    nested: () => Effect.die("unexpected nested permission"),
  }),
)

const it = testEffect(makePluginTestLayer(permissionLayer, generateLayer))

it.live("forwards calls through the Effect plugin host", () =>
  Effect.gen(function* () {
    generateCalls.text.length = 0
    generateCalls.image.length = 0
    generateCalls.decisions.length = 0
    permissionCalls.reply.length = 0
    permissionCalls.assert.length = 0
    const pluginService = yield* Plugin.Service
    const ctx = yield* PluginHost.make(pluginService, "fixture.forwarding")

    expect(yield* ctx.generate.text(textInput)).toEqual({ text: "SC generated" })
    expect(yield* ctx.experimental.generate.text(textInput)).toEqual({ text: "SC generated" })
    expect(yield* ctx.experimental.generate.image(imageInput)).toEqual({ images: [] })
    expect(yield* ctx.experimental.generate.decisions(decisionsInput)).toEqual({
      answers: [{ type: "predicate", name: "valid", probability: 1 }],
    })

    expect(yield* ctx.permission.list({ sessionID })).toEqual([pendingRequest])
    expect(yield* ctx.permission.get({ sessionID, requestID })).toEqual(pendingRequest)
    expect(
      yield* ctx.permission.reply({ sessionID, requestID, decision: "once", message: "approved" }),
    ).toBeUndefined()
    yield* ctx.permission.assert(permissionAssertInput)

    expect(generateCalls.text).toEqual([textInput, textInput])
    expect(generateCalls.image).toEqual([imageInput])
    expect(generateCalls.decisions).toEqual([decisionsInput])
    expect(permissionCalls.reply).toEqual([
      { requestID, reply: "once", message: "approved" },
    ])
    expect(permissionCalls.assert).toEqual([permissionAssertInput])
  }),
)

it.live("forwards calls through the Promise plugin facade", () =>
  Effect.gen(function* () {
    generateCalls.text.length = 0
    generateCalls.image.length = 0
    generateCalls.decisions.length = 0
    permissionCalls.reply.length = 0
    permissionCalls.assert.length = 0
    const pluginService = yield* Plugin.Service
    const host = yield* PluginHost.make(pluginService, "fixture.forwarding")

    yield* PluginPromise.fromPromise({
      id: "fixture.forwarding",
      async setup(ctx) {
        expect(await ctx.generate.text(textInput)).toEqual({ text: "SC generated" })
        expect(await ctx.experimental.generate.text(textInput)).toEqual({ text: "SC generated" })
        expect(await ctx.experimental.generate.image(imageInput)).toEqual({ images: [] })
        expect(await ctx.experimental.generate.decisions(decisionsInput)).toEqual({
          answers: [{ type: "predicate", name: "valid", probability: 1 }],
        })

        expect(await ctx.permission.list({ sessionID })).toEqual([pendingRequest])
        expect(await ctx.permission.get({ sessionID, requestID })).toEqual(pendingRequest)
        expect(
          await ctx.permission.reply({ sessionID, requestID, decision: "once", message: "approved" }),
        ).toBeUndefined()
        await ctx.permission.assert(permissionAssertInput)
      },
    }).effect(host)

    expect(generateCalls.text).toEqual([textInput, textInput])
    expect(generateCalls.image).toEqual([imageInput])
    expect(generateCalls.decisions).toEqual([decisionsInput])
    expect(permissionCalls.reply).toEqual([
      { requestID, reply: "once", message: "approved" },
    ])
    expect(permissionCalls.assert).toEqual([permissionAssertInput])
  }),
)
