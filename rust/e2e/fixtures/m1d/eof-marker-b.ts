import { writeFile } from "node:fs/promises"

export default async ({ directory }) => ({
  async dispose() {
    await writeFile(`${directory}/eof-marker-b`, "done")
  },
})
