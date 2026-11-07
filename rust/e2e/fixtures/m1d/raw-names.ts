import { tool } from "@opencode-ai/plugin"

const longName = "x".repeat(65)
const definition = (name: string) => tool({
  description: `Tool ${name}`,
  args: {},
  async execute() {
    return name
  },
})

export default async () => ({
  tool: {
    "a.b": definition("a.b"),
    a_b: definition("a_b"),
    [longName]: definition(longName),
  },
})
