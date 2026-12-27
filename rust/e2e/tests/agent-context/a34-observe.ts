import { appendFileSync } from "node:fs"

export const primary = ["a34-z", "a34-m", "a34-a", "build"] as const
export const ids = [...primary, "a34-previous", "a34-partial", "a34-missing"] as const

// Snapshot public values synchronously. A failed plugin cannot serve its observations over RPC.
export function observe(
  editor: { get(id: string): unknown; list(): readonly unknown[] },
  file: string,
) {
  return (stage: string, value: unknown = null) => {
    const entries = ids.map((id) => editor.get(id))
    const list = editor.list()
    appendFileSync(file, JSON.stringify({
      stage,
      value,
      entries: entries.map((entry) => entry === undefined ? null : entry),
      missing: entries.map((entry) => entry === undefined),
      array: Array.isArray(list),
      list,
    }) + "\n")
  }
}
