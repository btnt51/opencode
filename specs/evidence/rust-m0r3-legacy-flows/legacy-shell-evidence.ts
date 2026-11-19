import { describe, expect } from "bun:test"
import { Effect } from "effect"
import { CrossSpawnSpawner } from "@opencode-ai/core/cross-spawn-spawner"
import { AppNodeBuilder } from "@opencode-ai/core/effect/app-node-builder"
import { LayerNode } from "@opencode-ai/core/effect/layer-node"
import { Plugin } from "../../src/plugin/index"
import { RuntimeFlags } from "../../src/effect/runtime-flags"
import { TestInstance } from "../fixture/fixture"
import { testEffect } from "../lib/effect"
import { Account } from "../../src/account/account"
import { Auth } from "../../src/auth"
import { Npm } from "@opencode-ai/core/npm"
import { AccountTest } from "../fake/account"
import { AuthTest } from "../fake/auth"
import { NpmTest } from "../fake/npm"
import { pathToFileURL } from "url"

const it = testEffect(
  AppNodeBuilder.build(LayerNode.group([Plugin.node, CrossSpawnSpawner.node]), [
    [Auth.node, AuthTest.empty],
    [Account.node, AccountTest.empty],
    [Npm.node, NpmTest.noop],
    [RuntimeFlags.node, RuntimeFlags.layer({ disableDefaultPlugins: true })],
  ]),
)

const source = [
  "let initCount = 0",
  "export default async ({ $, directory }) => {",
  "  initCount += 1",
  '  const text = await $`printf \'%s\' ${"LF_SHELL space"}`.cwd(directory).quiet().text()',
  '  const pwd = await $`pwd`.cwd(directory).quiet().text()',
  '  const failed = await $`sh -c \'exit 7\'`.cwd(directory).nothrow().quiet()',
  '  await Bun.write(Bun.env.LF_RESULT, JSON.stringify({ initCount, text, pwd, failure: { exitCode: failed.exitCode, stdout: failed.stdout.toString(), stderr: failed.stderr.toString() }, directory }))',
  "  return {}",
  "}",
].join("\n")

describe("legacy plugin shell evidence", () => {
  it.instance("uses the host shell tag for interpolation, cwd, and nothrow", () =>
    Effect.gen(function* () {
      const test = yield* TestInstance
      yield* Effect.promise(() => Bun.write(`${test.directory}/plugin.ts`, source))
      yield* Effect.promise(() => Bun.write(`${test.directory}/opencode.json`, JSON.stringify({ plugin: [pathToFileURL(`${test.directory}/plugin.ts`).href] })))
      const plugin = yield* Plugin.Service
      yield* plugin.init()
      const result = yield* Effect.promise(() => Bun.file(Bun.env.LF_RESULT).json())
      expect(result.text).toBe("LF_SHELL space")
      expect(result.pwd).toBe(`${test.directory}\n`)
      expect(result.failure).toEqual({ exitCode: 7, stdout: "", stderr: "" })
      expect(result.directory).toBe(test.directory)
      expect(result.initCount).toBe(1)
      expect(Bun.env.LF_RESULT).toBeTruthy()
    }),
  )
})
