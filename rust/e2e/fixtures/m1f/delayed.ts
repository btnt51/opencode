import type { Plugin } from "@opencode-ai/plugin"
import { writeFile } from "node:fs/promises"

const fixture: Plugin = async ({ directory }) => {
  await new Promise((resolve) => setTimeout(resolve, 6000))
  return {
    async dispose() {
      await writeFile(`${directory}/delayed-disposed`, "done")
    },
  }
}

export default fixture
