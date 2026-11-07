import { writeFileSync } from "node:fs"

writeFileSync(new URL("./bun-cpu.pid", import.meta.url), String(process.pid))
while (true) {}
