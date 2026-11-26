import { expect } from "bun:test"
import { Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer).live
const providerID = "ed-provider"
const modelAID = "ed-model-a"
const modelBID = "ed-model-b"
const modelCID = "ed-model-c"
const provider = { id: providerID, name: "ED Provider", activation: "enabled", package: "" }
const model = (id: string) => ({
  id,
  modelID: id,
  providerID,
  name: id,
  capabilities: { tools: true, input: ["text", "image"], output: ["text"] },
  variants: [],
  time: { released: 0 },
  cost: [],
  status: "active",
  enabled: true,
  limit: { context: 200000, output: 32000 },
})

it("Effect editor catalogs expose scoped mutations", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const ctx = yield* PluginHost.make(plugins, "fixture.ed-editor-catalog-effect")
    const before = {
      agents: (yield* ctx.agent.list()).data,
      providers: (yield* ctx.provider.list()).data,
      models: (yield* ctx.model.list()).data,
      skills: (yield* ctx.skill.list()).data,
      references: (yield* ctx.reference.list()).data,
      integrations: (yield* ctx.integration.list()).data,
    }

    let providerRebuilds = 0
    const providerRegistration = yield* ctx.provider.transform((editor) => {
      providerRebuilds++
      editor.add({ info: provider, models: [model(modelAID)] })
      expect(editor.get(providerID)?.models.get(modelBID)).toBeUndefined()
      expect(editor.get(providerID)?.models.get(modelCID)).toBeUndefined()
      editor.models.set(providerID, [model(modelAID), model(modelBID), model(modelCID)])
      expect(editor.get(providerID)?.models.get(modelBID)).toMatchObject({ id: modelBID })
      editor.models.update(providerID, modelAID, (entry) => { entry.name = "ED Model A updated" })
      expect(editor.get(providerID)?.provider).toMatchObject({ id: providerID, name: "ED Provider" })
      expect(editor.list().some((entry) => entry.provider.id === providerID)).toBe(true)
    })
    expect((yield* ctx.provider.list()).data.some((entry) => entry.id === providerID)).toBe(true)
    expect((yield* ctx.provider.get({ providerID })).data).toMatchObject(provider)
    const providerRemoval = yield* ctx.provider.transform((editor) => {
      editor.models.remove(providerID, modelBID)
      expect(editor.get(providerID)?.models.get(modelBID)).toBeUndefined()
    })

    const modelRegistration = yield* ctx.model.transform((editor) => {
      editor.default.set(providerID, modelAID)
      expect(editor.list(providerID).some((entry) => entry.id === modelAID)).toBe(true)
      expect(editor.get(providerID, modelAID)).toMatchObject({ id: modelAID, name: "ED Model A updated" })
      expect(editor.default.get()).toMatchObject({ providerID, modelID: modelAID })
      expect(editor.provider.list().some((entry) => entry.provider.id === providerID)).toBe(true)
      expect(editor.provider.get(providerID)?.provider).toMatchObject({ id: providerID, name: "ED Provider" })
      editor.update(providerID, modelAID, (entry) => { entry.name = "ED Model A public update" })
      editor.remove(providerID, modelCID)
    })
    expect((yield* ctx.model.list()).data.some((entry) => entry.id === modelAID)).toBe(true)
    expect((yield* ctx.model.list()).data.find((entry) => entry.providerID === providerID && entry.id === modelAID)).toMatchObject({ name: "ED Model A public update" })
    const modelDefault = yield* ctx.model.transform((editor) => {
      editor.default.set(providerID, modelAID)
      expect(editor.list(providerID).some((entry) => entry.id === modelCID)).toBe(false)
    })
    expect((yield* ctx.model.list()).data.some((entry) => entry.providerID === providerID && entry.id === modelCID)).toBe(false)
    yield* modelDefault.dispose
    yield* modelRegistration.dispose

    const skillRegistration = yield* ctx.skill.transform((editor) => {
      editor.add({ id: "ed-skill", name: "ED Skill", path: "/tmp/ed-skill/SKILL.md", content: "ED content" })
      editor.update("ed-skill", (skill) => { skill.description = "ED updated description" })
      expect(editor.get("ed-skill")).toMatchObject({ id: "ed-skill", name: "ED Skill", description: "ED updated description" })
      expect(editor.list().some((entry) => entry.id === "ed-skill")).toBe(true)
    })
    expect((yield* ctx.skill.list()).data).toContainEqual(expect.objectContaining({ id: "ed-skill", description: "ED updated description" }))
    const skillRemoval = yield* ctx.skill.transform((editor) => {
      editor.remove("ed-skill")
      expect(editor.get("ed-skill")).toBeUndefined()
    })

    const referencePath = process.env.OPENCODE_TEST_ROOT
    expect(referencePath).toBeTruthy()
    const referenceRegistration = yield* ctx.reference.transform((editor) => {
      editor.add("ed-docs", { type: "local", path: referencePath! })
      expect(editor.get("ed-docs")).toEqual({ type: "local", path: referencePath })
      expect(editor.list()).toContainEqual(["ed-docs", { type: "local", path: referencePath }])
    })
    expect((yield* ctx.reference.list()).data).toContainEqual({ name: "ed-docs", path: referencePath, source: { type: "local", path: referencePath } })
    const referenceRemoval = yield* ctx.reference.transform((editor) => {
      editor.remove("ed-docs")
      expect(editor.get("ed-docs")).toBeUndefined()
    })

    const integrationRegistration = yield* ctx.integration.transform((editor) => {
      editor.method.update({ integrationID: providerID, method: { type: "key", label: "ED key" } })
      editor.update(providerID, (entry) => { entry.name = "ED Integration" })
      expect(editor.get(providerID)).toMatchObject({ id: providerID, name: "ED Integration" })
      expect(editor.list()).toContainEqual(expect.objectContaining({ id: providerID, name: "ED Integration" }))
      expect(editor.method.list(providerID)).toContainEqual(expect.objectContaining({ type: "key", label: "ED key" }))
    })
    const integrationRemoval = yield* ctx.integration.transform((editor) => {
      editor.method.update({ integrationID: providerID, method: { type: "key", label: "ED key updated" } })
      const method = editor.method.list(providerID).find((entry) => entry.type === "key")
      expect(method).toMatchObject({ type: "key", label: "ED key updated" })
      expect(editor.method.list(providerID)).toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))
      if (method) editor.method.remove(providerID, method)
      expect(editor.method.list(providerID)).not.toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))
      expect(editor.get(providerID)).toMatchObject({ id: providerID, name: "ED Integration" })
      editor.remove(providerID)
      expect(editor.get(providerID)).toBeUndefined()
    })

    const agentRegistration = yield* ctx.agent.transform((editor) => {
      editor.update("reviewer", (agent) => {
        agent.mode = "primary"
        agent.description = "ED reviewer"
      })
      editor.default("reviewer")
      expect(editor.get("reviewer")).toMatchObject({ id: "reviewer", mode: "primary", description: "ED reviewer" })
      expect(editor.list().some((entry) => entry.id === "reviewer")).toBe(true)
    })
    expect((yield* ctx.agent.list()).data[0]).toMatchObject({ id: "reviewer", mode: "primary", description: "ED reviewer" })
    expect((yield* ctx.agent.get({ agentID: "reviewer" })).data).toMatchObject({ id: "reviewer", description: "ED reviewer" })
    const agentRemoval = yield* ctx.agent.transform((editor) => {
      editor.remove("reviewer")
      expect(editor.get("reviewer")).toBeUndefined()
    })
    const providerUpdate = yield* ctx.provider.transform((editor) => {
      editor.update(providerID, (entry) => { entry.name = "ED Provider updated" })
      expect(editor.get(providerID)?.provider).toMatchObject({ name: "ED Provider updated" })
    })
    expect((yield* ctx.provider.get({ providerID })).data).toMatchObject({ name: "ED Provider updated" })
    const providerDelete = yield* ctx.provider.transform((editor) => {
      editor.remove(providerID)
      expect(editor.get(providerID)).toBeUndefined()
    })
    expect((yield* ctx.provider.list()).data.some((entry) => entry.id === providerID)).toBe(false)

    const callsBeforeDispose = providerRebuilds
    yield* agentRemoval.dispose
    yield* agentRegistration.dispose
    yield* providerDelete.dispose
    yield* providerUpdate.dispose
    yield* integrationRemoval.dispose
    yield* integrationRegistration.dispose
    yield* referenceRemoval.dispose
    yield* referenceRegistration.dispose
    yield* skillRemoval.dispose
    yield* skillRegistration.dispose
    yield* providerRemoval.dispose
    yield* providerRegistration.dispose
    expect(providerRebuilds).toBeGreaterThan(callsBeforeDispose)
    expect((yield* ctx.agent.list()).data).toEqual(before.agents)
    expect((yield* ctx.provider.list()).data).toEqual(before.providers)
    expect((yield* ctx.model.list()).data).toEqual(before.models)
    expect((yield* ctx.skill.list()).data).toEqual(before.skills)
    expect((yield* ctx.reference.list()).data).toEqual(before.references)
    expect((yield* ctx.integration.list()).data).toEqual(before.integrations)
  }),
)

it("Promise editor catalogs expose scoped mutations", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.ed-editor-catalog-promise")
    yield* PluginPromise.fromPromise({
      id: "fixture.ed-editor-catalog-promise",
      async setup(ctx) {
        const before = {
          agents: (await ctx.agent.list()).data,
          providers: (await ctx.provider.list()).data,
          models: (await ctx.model.list()).data,
          skills: (await ctx.skill.list()).data,
          references: (await ctx.reference.list()).data,
          integrations: (await ctx.integration.list()).data,
        }
        let providerRebuilds = 0
        const providerRegistration = await ctx.provider.transform((editor) => {
          providerRebuilds++
          editor.add({ info: provider, models: [model(modelAID)] })
          expect(editor.get(providerID)?.models.get(modelBID)).toBeUndefined()
          expect(editor.get(providerID)?.models.get(modelCID)).toBeUndefined()
          editor.models.set(providerID, [model(modelAID), model(modelBID), model(modelCID)])
          expect(editor.get(providerID)?.models.get(modelBID)).toMatchObject({ id: modelBID })
          editor.models.update(providerID, modelAID, (entry) => { entry.name = "ED Model A updated" })
          expect(editor.get(providerID)?.provider).toMatchObject({ id: providerID })
          expect(editor.list().some((entry) => entry.provider.id === providerID)).toBe(true)
        })
        expect((await ctx.provider.list()).data.some((entry) => entry.id === providerID)).toBe(true)
        expect((await ctx.provider.get({ providerID })).data).toMatchObject(provider)
        const providerRemoval = await ctx.provider.transform((editor) => {
          editor.models.remove(providerID, modelBID)
          expect(editor.get(providerID)?.models.get(modelBID)).toBeUndefined()
        })
        const modelRegistration = await ctx.model.transform((editor) => {
          editor.default.set(providerID, modelAID)
          expect(editor.list(providerID).some((entry) => entry.id === modelAID)).toBe(true)
          expect(editor.get(providerID, modelAID)).toMatchObject({ id: modelAID, name: "ED Model A updated" })
          expect(editor.default.get()).toMatchObject({ providerID, modelID: modelAID })
          expect(editor.provider.list().some((entry) => entry.provider.id === providerID)).toBe(true)
          expect(editor.provider.get(providerID)?.provider).toMatchObject({ id: providerID })
          editor.update(providerID, modelAID, (entry) => { entry.name = "ED Model A public update" })
          editor.remove(providerID, modelCID)
        })
        expect((await ctx.model.list()).data.some((entry) => entry.id === modelAID)).toBe(true)
        expect((await ctx.model.list()).data.find((entry) => entry.providerID === providerID && entry.id === modelAID)).toMatchObject({ name: "ED Model A public update" })
        const modelDefault = await ctx.model.transform((editor) => {
          editor.default.set(providerID, modelAID)
          expect(editor.list(providerID).some((entry) => entry.id === modelCID)).toBe(false)
        })
        expect((await ctx.model.list()).data.some((entry) => entry.providerID === providerID && entry.id === modelCID)).toBe(false)
        await modelDefault.dispose()
        await modelRegistration.dispose()
        const skillRegistration = await ctx.skill.transform((editor) => {
          editor.add({ id: "ed-skill", name: "ED Skill", path: "/tmp/ed-skill/SKILL.md", content: "ED content" })
          editor.update("ed-skill", (skill) => { skill.description = "ED updated description" })
          expect(editor.get("ed-skill")).toMatchObject({ id: "ed-skill", description: "ED updated description" })
          expect(editor.list().some((entry) => entry.id === "ed-skill")).toBe(true)
        })
        expect((await ctx.skill.list()).data).toContainEqual(expect.objectContaining({ id: "ed-skill", description: "ED updated description" }))
        const skillRemoval = await ctx.skill.transform((editor) => {
          editor.remove("ed-skill")
          expect(editor.get("ed-skill")).toBeUndefined()
        })
        const referencePath = process.env.OPENCODE_TEST_ROOT
        expect(referencePath).toBeTruthy()
        const referenceRegistration = await ctx.reference.transform((editor) => {
          editor.add("ed-docs", { type: "local", path: referencePath! })
          expect(editor.get("ed-docs")).toEqual({ type: "local", path: referencePath })
          expect(editor.list()).toContainEqual(["ed-docs", { type: "local", path: referencePath }])
        })
        expect((await ctx.reference.list()).data).toContainEqual({ name: "ed-docs", path: referencePath, source: { type: "local", path: referencePath } })
        const referenceRemoval = await ctx.reference.transform((editor) => {
          editor.remove("ed-docs")
          expect(editor.get("ed-docs")).toBeUndefined()
        })
        const integrationRegistration = await ctx.integration.transform((editor) => {
          editor.method.update({ integrationID: providerID, method: { type: "key", label: "ED key" } })
          editor.update(providerID, (entry) => { entry.name = "ED Integration" })
          expect(editor.get(providerID)).toMatchObject({ id: providerID, name: "ED Integration" })
          expect(editor.list()).toContainEqual(expect.objectContaining({ id: providerID, name: "ED Integration" }))
          expect(editor.method.list(providerID)).toContainEqual(expect.objectContaining({ type: "key", label: "ED key" }))
        })
        const integrationRemoval = await ctx.integration.transform((editor) => {
          editor.method.update({ integrationID: providerID, method: { type: "key", label: "ED key updated" } })
          const method = editor.method.list(providerID).find((entry) => entry.type === "key")
          expect(method).toMatchObject({ type: "key", label: "ED key updated" })
          expect(editor.method.list(providerID)).toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))
          if (method) editor.method.remove(providerID, method)
          expect(editor.method.list(providerID)).not.toContainEqual(expect.objectContaining({ type: "key", label: "ED key updated" }))
          expect(editor.get(providerID)).toMatchObject({ id: providerID, name: "ED Integration" })
          editor.remove(providerID)
          expect(editor.get(providerID)).toBeUndefined()
        })
        const agentRegistration = await ctx.agent.transform((editor) => {
          editor.update("reviewer", (agent) => {
            agent.mode = "primary"
            agent.description = "ED reviewer"
          })
          editor.default("reviewer")
          expect(editor.get("reviewer")).toMatchObject({ id: "reviewer", mode: "primary", description: "ED reviewer" })
          expect(editor.list().some((entry) => entry.id === "reviewer")).toBe(true)
        })
        expect((await ctx.agent.list()).data[0]).toMatchObject({ id: "reviewer", mode: "primary", description: "ED reviewer" })
        expect((await ctx.agent.get({ agentID: "reviewer" })).data).toMatchObject({ id: "reviewer", description: "ED reviewer" })
        const agentRemoval = await ctx.agent.transform((editor) => {
          editor.remove("reviewer")
          expect(editor.get("reviewer")).toBeUndefined()
        })
        const providerUpdate = await ctx.provider.transform((editor) => {
          editor.update(providerID, (entry) => { entry.name = "ED Provider updated" })
          expect(editor.get(providerID)?.provider).toMatchObject({ name: "ED Provider updated" })
        })
        expect((await ctx.provider.get({ providerID })).data).toMatchObject({ name: "ED Provider updated" })
        const providerDelete = await ctx.provider.transform((editor) => {
          editor.remove(providerID)
          expect(editor.get(providerID)).toBeUndefined()
        })
        expect((await ctx.provider.list()).data.some((entry) => entry.id === providerID)).toBe(false)
        const callsBeforeDispose = providerRebuilds
        await agentRemoval.dispose()
        await agentRegistration.dispose()
        await providerDelete.dispose()
        await providerUpdate.dispose()
        await integrationRemoval.dispose()
        await integrationRegistration.dispose()
        await referenceRemoval.dispose()
        await referenceRegistration.dispose()
        await skillRemoval.dispose()
        await skillRegistration.dispose()
        await providerRemoval.dispose()
        await providerRegistration.dispose()
        expect(providerRebuilds).toBeGreaterThan(callsBeforeDispose)
        expect((await ctx.agent.list()).data).toEqual(before.agents)
        expect((await ctx.provider.list()).data).toEqual(before.providers)
        expect((await ctx.model.list()).data).toEqual(before.models)
        expect((await ctx.skill.list()).data).toEqual(before.skills)
        expect((await ctx.reference.list()).data).toEqual(before.references)
        expect((await ctx.integration.list()).data).toEqual(before.integrations)
      },
    }).effect(host)
  }),
)
