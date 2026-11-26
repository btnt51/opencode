import { expect } from "bun:test"
import { Credential } from "@opencode/core/credential"
import { Plugin } from "@opencode/core/plugin"
import { PluginHost } from "@opencode/core/plugin/host"
import { PluginPromise } from "@opencode/core/plugin/promise"
import { Effect } from "effect"
import { testEffect } from "../../../packages/core/test/lib/effect"
import { PluginTestLayer } from "../../../packages/core/test/plugin/fixture"

const it = testEffect(PluginTestLayer)

it.live("Effect integration methods store and activate credentials", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const plugin = yield* PluginHost.make(plugins, "fixture.integration")
    const credentials = yield* Credential.Service

    yield* plugin.integration.transform((editor) => {
      editor.method.update({
        integrationID: "sc-provider",
        method: { id: "sc-code", type: "oauth", label: "SC OAuth" },
        authorize: () =>
          Effect.succeed({
            mode: "code",
            url: "https://example.invalid/sc",
            instructions: "Paste",
            callback: (code: string) =>
              Effect.succeed({
                type: "oauth",
                methodID: "sc-code",
                access: "sc-access",
                refresh: "sc-refresh",
                expires: 4102444800000,
                metadata: { code },
              }),
          }),
      })
      editor.method.update({ integrationID: "sc-provider", method: { type: "key", label: "SC Key" } })
      editor.method.update({
        integrationID: "sc-provider",
        method: { id: "sc-external", type: "external", label: "SC External" },
      })
    })

    const oauth = yield* plugin.integration.oauth.connect({
      integrationID: "sc-provider",
      methodID: "sc-code",
      label: "SC OAuth owned",
    })
    expect(oauth.data.mode).toBe("code")
    expect((yield* plugin.integration.oauth.status({
      integrationID: "sc-provider",
      attemptID: oauth.data.attemptID,
    })).data.status).toBe("pending")
    yield* plugin.integration.oauth.complete({
      integrationID: "sc-provider",
      attemptID: oauth.data.attemptID,
      code: "1234",
    })
    expect((yield* plugin.integration.oauth.status({
      integrationID: "sc-provider",
      attemptID: oauth.data.attemptID,
    })).data.status).toBe("complete")

    const oauthEntry = (yield* credentials.list("sc-provider")).find((entry) => entry.label === "SC OAuth owned")
    expect(oauthEntry).toBeDefined()
    expect(oauthEntry?.value).toEqual({
      type: "oauth",
      methodID: "sc-code",
      access: "sc-access",
      refresh: "sc-refresh",
      expires: 4102444800000,
      metadata: { code: "1234" },
    })

    yield* plugin.credential.activate({ credentialID: oauthEntry!.id })
    const connection = yield* plugin.integration.connection.active("sc-provider")
    expect(connection).toMatchObject({
      type: "credential",
      id: oauthEntry!.id,
      label: "SC OAuth owned",
      method: "oauth",
    })
    expect(yield* plugin.integration.connection.resolve(connection!)).toEqual(oauthEntry!.value)

    yield* plugin.integration.connection.status({
      integrationID: "sc-provider",
      connection: connection!,
      status: { status: "needs_auth", message: "Fixture notice" },
    })
    expect((yield* plugin.integration.get({ integrationID: "sc-provider" })).data.connections).toContainEqual(
      expect.objectContaining({ id: oauthEntry!.id, status: { status: "needs_auth", message: "Fixture notice" } }),
    )
    yield* plugin.integration.connection.status({
      integrationID: "sc-provider",
      connection: connection!,
      status: undefined,
    })
    const cleared = (yield* plugin.integration.get({ integrationID: "sc-provider" })).data.connections.find(
      (item) => item.type === "credential" && item.id === oauthEntry!.id,
    )
    expect(cleared?.status).toBeUndefined()

    const pending = yield* plugin.integration.oauth.connect({ integrationID: "sc-provider", methodID: "sc-code" })
    yield* plugin.integration.oauth.cancel({ integrationID: "sc-provider", attemptID: pending.data.attemptID })

    yield* plugin.integration.connect.key({
      integrationID: "sc-provider",
      key: "sc-key-value",
      label: "SC Key owned",
    })
    yield* plugin.integration.connect.external({
      integrationID: "sc-provider",
      methodID: "sc-external",
      label: "SC External owned",
    })
    const entries = yield* credentials.list("sc-provider")
    expect(entries).toContainEqual(
      expect.objectContaining({ label: "SC Key owned", value: { type: "key", key: "sc-key-value" } }),
    )
    expect(entries).toContainEqual(
      expect.objectContaining({
        label: "SC External owned",
        value: { type: "external", methodID: "sc-external" },
      }),
    )
  }),
)

it.live("Promise integration methods store and activate credentials", () =>
  Effect.gen(function* () {
    const plugins = yield* Plugin.Service
    const host = yield* PluginHost.make(plugins, "fixture.integration")
    const credentials = yield* Credential.Service
    const effectContext = yield* Effect.context()

    yield* PluginPromise.fromPromise({
      id: "fixture.integration",
      async setup(ctx) {
        await ctx.integration.transform((editor) => {
          editor.method.update({
            integrationID: "sc-provider",
            method: { id: "sc-code", type: "oauth", label: "SC OAuth" },
            authorize: async () => ({
              mode: "code",
              url: "https://example.invalid/sc",
              instructions: "Paste",
              callback: async (code: string) => ({
                type: "oauth",
                methodID: "sc-code",
                access: "sc-access",
                refresh: "sc-refresh",
                expires: 4102444800000,
                metadata: { code },
              }),
            }),
          })
          editor.method.update({ integrationID: "sc-provider", method: { type: "key", label: "SC Key" } })
          editor.method.update({
            integrationID: "sc-provider",
            method: { id: "sc-external", type: "external", label: "SC External" },
          })
        })

        const oauth = await ctx.integration.oauth.connect({
          integrationID: "sc-provider",
          methodID: "sc-code",
          label: "SC OAuth owned",
        })
        expect(oauth.data.mode).toBe("code")
        expect((await ctx.integration.oauth.status({
          integrationID: "sc-provider",
          attemptID: oauth.data.attemptID,
        })).data.status).toBe("pending")
        await ctx.integration.oauth.complete({
          integrationID: "sc-provider",
          attemptID: oauth.data.attemptID,
          code: "1234",
        })
        expect((await ctx.integration.oauth.status({
          integrationID: "sc-provider",
          attemptID: oauth.data.attemptID,
        })).data.status).toBe("complete")

        const oauthEntry = (await Effect.runPromiseWith(effectContext)(credentials.list("sc-provider"))).find(
          (entry) => entry.label === "SC OAuth owned",
        )
        expect(oauthEntry).toBeDefined()
        expect(oauthEntry).toMatchObject({
          integrationID: "sc-provider",
          label: "SC OAuth owned",
          value: {
            type: "oauth",
            methodID: "sc-code",
            access: "sc-access",
            refresh: "sc-refresh",
            expires: 4102444800000,
            metadata: { code: "1234" },
          },
        })

        await ctx.credential.activate({ credentialID: oauthEntry!.id })
        const connection = await ctx.integration.connection.active("sc-provider")
        expect(connection).toMatchObject({
          type: "credential",
          id: oauthEntry!.id,
          label: "SC OAuth owned",
          method: "oauth",
        })
        expect(await ctx.integration.connection.resolve(connection!)).toEqual(oauthEntry!.value)

        await ctx.integration.connection.status({
          integrationID: "sc-provider",
          connection: connection!,
          status: { status: "needs_auth", message: "Fixture notice" },
        })
        expect((await ctx.integration.get({ integrationID: "sc-provider" })).data.connections).toContainEqual(
          expect.objectContaining({ id: oauthEntry!.id, status: { status: "needs_auth", message: "Fixture notice" } }),
        )
        await ctx.integration.connection.status({
          integrationID: "sc-provider",
          connection: connection!,
          status: undefined,
        })
        const cleared = (await ctx.integration.get({ integrationID: "sc-provider" })).data.connections.find(
          (item) => item.type === "credential" && item.id === oauthEntry!.id,
        )
        expect(cleared?.status).toBeUndefined()

        const pending = await ctx.integration.oauth.connect({ integrationID: "sc-provider", methodID: "sc-code" })
        await ctx.integration.oauth.cancel({ integrationID: "sc-provider", attemptID: pending.data.attemptID })

        await ctx.integration.connect.key({
          integrationID: "sc-provider",
          key: "sc-key-value",
          label: "SC Key owned",
        })
        await ctx.integration.connect.external({
          integrationID: "sc-provider",
          methodID: "sc-external",
          label: "SC External owned",
        })
        const entries = await Effect.runPromiseWith(effectContext)(credentials.list("sc-provider"))
        expect(entries).toContainEqual(
          expect.objectContaining({ label: "SC Key owned", value: { type: "key", key: "sc-key-value" } }),
        )
        expect(entries).toContainEqual(
          expect.objectContaining({
            label: "SC External owned",
            value: { type: "external", methodID: "sc-external" },
          }),
        )
      },
    }).effect(host)
  }),
)
