import { appendFile } from "node:fs/promises"

export default async ({ directory }) => ({
  before: async () => {},
  async dispose() {
    await appendFile(`${directory}/throwing-dispose-count`, "attempt\n")
    throw new Error("PRIVATE_DISPOSE_SENTINEL_M1D")
  },
})
