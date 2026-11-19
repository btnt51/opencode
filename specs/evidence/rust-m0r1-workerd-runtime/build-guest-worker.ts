const here = import.meta.dir
const result = await Bun.build({
  entrypoints: [here + "/guest-worker.ts"],
  outdir: here + "/built",
  conditions: ["workerd"],
  target: "node",
  format: "esm",
  naming: "worker.mjs",
  sourcemap: "none",
  external: ["cloudflare:*"],
  throw: false,
})
for (const item of result.logs) console.error(String(item))
if (!result.success) process.exit(1)
const transpiler = new Bun.Transpiler({ loader: "js" })
for (const file of result.outputs) {
  const text = await file.text()
  const externals = transpiler.scanImports(text).map((entry) => ({ ...entry, static: entry.kind !== "dynamic-import" }))
  const incompatible = externals.filter((entry) => entry.static && /^(bun:|bun$)/.test(entry.path))
  if (incompatible.length) throw new Error("Worker bundle leaked Bun-only static dependencies")
  console.log(JSON.stringify({path:file.path,bytes:file.size,externals},null,2))
}
