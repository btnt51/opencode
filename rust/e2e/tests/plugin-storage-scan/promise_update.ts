import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const prefix = "scan:%_:/雪/"
const marker = "/sandbox/markers/storage-scan.jsonl"

async function allPages(ctx) {
  let page = await ctx.storage.scan({ prefix: "", limit: 1000 })
  const pages = [page]
  for (let index = 0; index < 1 && Object.prototype.hasOwnProperty.call(page, "next"); index++) {
    page = await ctx.storage.scan({ prefix: "", after: page.next, limit: 1000 })
    pages.push(page)
  }
  if (Object.prototype.hasOwnProperty.call(page, "next")) throw new Error("empty-prefix scan cursor did not terminate")
  return pages
}

export default Plugin.define({
  id: "fixture.storage.scan.shared",
  async setup(ctx) {
    const before = await ctx.storage.scan({ prefix, limit: 3 })
    const emptyFirst = await ctx.storage.scan({ prefix: "", limit: 1 })
    const emptyNext = await ctx.storage.scan({ prefix: "", after: emptyFirst.next, limit: 1 })
    await ctx.storage.set(prefix + "beta", { updated: true })
    const after = await ctx.storage.scan({ prefix, limit: 3 })
    const all = await allPages(ctx)
    await appendFile(marker, JSON.stringify({ phase: "promise-update", before, after, emptyFirst, emptyNext, all }) + "\n")
  },
})
