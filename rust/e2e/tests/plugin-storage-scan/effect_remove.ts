import { appendFile } from "node:fs/promises"
import { Plugin } from "@opencode/plugin/effect"
import { Effect } from "effect"

const prefix = "scan:%_:/雪/"
const marker = "/sandbox/markers/storage-scan.jsonl"

function allPages(ctx) {
  return Effect.gen(function* () {
    let page = yield* ctx.storage.scan({ prefix: "", limit: 1000 })
    const pages = [page]
    for (let index = 0; index < 1 && Object.prototype.hasOwnProperty.call(page, "next"); index++) {
      page = yield* ctx.storage.scan({ prefix: "", after: page.next, limit: 1000 })
      pages.push(page)
    }
    if (Object.prototype.hasOwnProperty.call(page, "next")) throw new Error("empty-prefix scan cursor did not terminate")
    return pages
  })
}

function limitPages(ctx) {
  return Effect.gen(function* () {
    let page = yield* ctx.storage.scan({ prefix: "limits/", limit: 100 })
    const pages = [page]
    for (let index = 0; index < 10 && Object.prototype.hasOwnProperty.call(page, "next"); index++) {
      page = yield* ctx.storage.scan({ prefix: "limits/", after: page.next, limit: 100 })
      pages.push(page)
    }
    if (Object.prototype.hasOwnProperty.call(page, "next")) throw new Error("limit scan cursor did not terminate")
    return pages
  })
}

export default Plugin.define({
  id: "fixture.storage.scan.shared",
  effect: (ctx) => Effect.gen(function* () {
    const beforeRemove = yield* ctx.storage.scan({ prefix, limit: 3 })
    const beforeRemoveAgain = yield* ctx.storage.scan({ prefix, limit: 3 })
    const emptyFirst = yield* ctx.storage.scan({ prefix: "", limit: 1 })
    const emptyNext = yield* ctx.storage.scan({ prefix: "", after: emptyFirst.next, limit: 1 })
    const limits = {
      default: yield* ctx.storage.scan({ prefix: "limits/" }),
      nan: yield* ctx.storage.scan({ prefix: "limits/", limit: Number.NaN }),
      tenThousand: yield* ctx.storage.scan({ prefix: "limits/", limit: 10000 }),
      infinity: yield* ctx.storage.scan({ prefix: "limits/", limit: Number.POSITIVE_INFINITY }),
      fraction: yield* ctx.storage.scan({ prefix: "limits/", limit: 2.9 }),
      zero: yield* ctx.storage.scan({ prefix: "limits/", limit: 0 }),
      negative: yield* ctx.storage.scan({ prefix: "limits/", limit: -10 }),
      negativeInfinity: yield* ctx.storage.scan({ prefix: "limits/", limit: Number.NEGATIVE_INFINITY }),
    }
    const pages = yield* limitPages(ctx)
    yield* ctx.storage.remove(prefix + "beta")
    const afterRemove = yield* ctx.storage.scan({ prefix, limit: 3 })
    const emptyAfterRemove = yield* allPages(ctx)
    yield* Effect.promise(() => appendFile(marker, JSON.stringify({
      phase: "effect-remove",
      beforeRemove,
      beforeRemoveAgain,
      emptyFirst,
      emptyNext,
      limits: { ...limits, pages },
      afterRemove,
      emptyAfterRemove,
    }) + "\n"))
  }),
})
