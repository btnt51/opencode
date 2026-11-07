import { OpenCode } from "../../packages/sdk/src/index"
const directory = process.env.OPENCODE_TEST_HOME!
const start = performance.now()
const sdk = await OpenCode.create({
  database: { path: ":memory:" },
  config: { directory, project: false, content: "{}" },
  models: { fetch: false },
  fs: { filewatcher: false, fff: false },
})
const opened = performance.now()
try {
  const result = await sdk.agent.list({ location: { directory } })
  const listed = performance.now()
  await sdk.close()
  const closed = performance.now()
  process.stdout.write(
    JSON.stringify({
      agent_count: result.data.length,
      open_ms: opened - start,
      list_ms: listed - opened,
      close_ms: closed - listed,
    }) + "\n",
  )
} catch (error) {
  await sdk.close()
  throw error
}
