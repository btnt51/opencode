import { writeFile } from "node:fs/promises"

export default async ({ directory }) => ({
  async dispose() {
    await writeFile(`${directory}/close-marker-a`, "done")
  },
})
