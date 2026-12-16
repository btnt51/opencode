import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin"

const prefix = "scan:%_:/雪/"
const marker = "/sandbox/markers/storage-scan.jsonl"

export default Plugin.define({
  id: "fixture.storage.scan.shared",
  async setup(ctx) {
    await ctx.storage.set(prefix + "beta", { order: 2 })
    await ctx.storage.set(prefix + "alpha", { order: 1 })
    await ctx.storage.set(prefix + "éclair", { order: 3 })
    await ctx.storage.set("scan:other", { outside: true })
    await ctx.storage.set("scan:XX:/雪/decoy", { outside: true })
    await ctx.storage.set(prefix + "beta", null)
    await ctx.storage.set("", { empty: true })
    await ctx.storage.set("!", { nonempty: true })
    for (let index = 0; index <= 1000; index++) {
      const key = "limits/" + String(index).padStart(4, "0")
      await ctx.storage.set(key, key)
    }

    const first = await ctx.storage.scan({ prefix, limit: 2 })
    const firstAgain = await ctx.storage.scan({ prefix, limit: 2 })
    const second = await ctx.storage.scan({ prefix, after: first.next })
    const afterLast = await ctx.storage.scan({ prefix, after: prefix + "éclair" })
    const missing = await ctx.storage.scan({ prefix: "missing:%_:/雪/" })
    const three = await ctx.storage.scan({ prefix, limit: 3 })
    const literal = await ctx.storage.scan({ prefix: prefix + "%_" })
    const emptyFirst = await ctx.storage.scan({ prefix: "", limit: 1 })
    const emptyNext = await ctx.storage.scan({ prefix: "", after: emptyFirst.next, limit: 1 })

    const limits = {
      default: await ctx.storage.scan({ prefix: "limits/" }),
      nan: await ctx.storage.scan({ prefix: "limits/", limit: Number.NaN }),
      tenThousand: await ctx.storage.scan({ prefix: "limits/", limit: 10000 }),
      infinity: await ctx.storage.scan({ prefix: "limits/", limit: Number.POSITIVE_INFINITY }),
      fraction: await ctx.storage.scan({ prefix: "limits/", limit: 2.9 }),
      zero: await ctx.storage.scan({ prefix: "limits/", limit: 0 }),
      negative: await ctx.storage.scan({ prefix: "limits/", limit: -10 }),
      negativeInfinity: await ctx.storage.scan({ prefix: "limits/", limit: Number.NEGATIVE_INFINITY }),
    }
    let page = await ctx.storage.scan({ prefix: "limits/", limit: 100 })
    const pages = [page]
    for (let index = 0; index < 10 && Object.prototype.hasOwnProperty.call(page, "next"); index++) {
      page = await ctx.storage.scan({ prefix: "limits/", after: page.next, limit: 100 })
      pages.push(page)
    }
    if (Object.prototype.hasOwnProperty.call(page, "next")) throw new Error("limit scan cursor did not terminate")

    await appendFile(marker, JSON.stringify({
      phase: "promise-seed",
      prefix: { first, firstAgain, second, afterLast, missing, three, literal, emptyFirst, emptyNext },
      limits: { ...limits, pages },
    }) + "\n")
  },
})
