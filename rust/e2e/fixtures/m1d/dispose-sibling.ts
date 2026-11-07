import { appendFile } from "node:fs/promises"

export default async ({ directory }) => ({
  async dispose() {
    await appendFile(`${directory}/sibling-dispose-count`, "attempt\n")
  },
})
