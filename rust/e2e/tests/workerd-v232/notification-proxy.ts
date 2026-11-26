import { resolve } from "node:path"

const [sourcePath, stagedPath] = Bun.argv.slice(2)
if (!sourcePath || !stagedPath) throw new Error("usage: bun notification-proxy.ts <source-test> <staged-test>")
if (resolve(sourcePath) === resolve(stagedPath)) throw new Error("source and staged test paths must differ")

const source = await Bun.file(sourcePath).text()
const legacySpecifier = '"effect/unstable/http"'
if (source.split(legacySpecifier).length !== 2) {
  throw new Error("expected exactly one historical effect/unstable/http specifier")
}

await Bun.write(stagedPath, source.replace(legacySpecifier, '"effect/http"'))
