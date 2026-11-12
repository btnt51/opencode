import input from "./input.json"

export default {
  id: "owned.auth.qualification",
  async setup(ctx) {
    const command = (name = "command") => [process.execPath, "--no-env-file", "/sandbox/config/" + name + ".js"]
    const grant = (methodID) => ({ type: "oauth", methodID, access: "owned-access", refresh: "owned-refresh", expires: 4102444800000 })
    const server = Bun.serve({
      hostname: "127.0.0.1", port: 49378,
      fetch(request) {
        const path = new URL(request.url).pathname
        if (path === "/.well-known/opencode") return Response.json({ auth: { command: command(), env: "OWNED_AUTH_KEY" } })
        if (path === "/no-auth/.well-known/opencode") return Response.json({})
        return new Response("Not found", { status: 404 })
      },
    })
    await ctx.integration.transform((editor) => {
      editor.update("owned-auth", (entry) => { entry.name = "Owned Auth" })
      editor.method.update({ integrationID: "owned-auth", method: { type: "key", ...(input.keyLabel ? { label: input.keyLabel } : {}) } })
      if (input.environment) editor.method.update({ integrationID: "owned-auth", method: { type: "env", names: ["OWNED_AUTH_TOKEN"] } })
      editor.update("owned-other", (entry) => { entry.name = input.ambiguousIntegration ? "Owned Auth" : "Other Auth" })
      editor.method.update({ integrationID: "owned-other", method: { type: "key" } })
      for (const id of input.methods.filter((id) => ["command", "progress", "nonzero", "empty", "missing", "pending-command"].includes(id))) {
        editor.method.update({ integrationID: "owned-auth", method: { type: "command", id, label: id === "command" ? "Owned command" : "Owned " + id, command: id === "missing" ? ["/sandbox/config/nonexistent-owned-executable"] : command(id) } })
      }
      for (const id of input.methods.filter((id) => !["key", "command", "progress", "nonzero", "empty", "missing", "pending-command"].includes(id))) {
        editor.method.update({
          integrationID: "owned-auth", method: { type: "oauth", id, label: id.startsWith("dup") ? "Duplicate" : "Owned " + id },
          authorize: async () => {
            if (id === "start-fail") throw new Error("Owned authorization creation rejected")
            const base = { url: "http://127.0.0.1:49378/authorize", instructions: "Owned authorization fixture" }
            if (id === "code") return { ...base, mode: "code", callback: async (code) => {
              if (code !== "owned-code") throw new Error("Owned code rejected")
              return grant(id)
            } }
            return { ...base, mode: "auto", ...(id === "expired" ? { expiresAt: Date.now() - 1 } : {}), callback: ["expired", "pending"].includes(id) ? new Promise(() => {}) : new Promise((resolve, reject) => {
              setTimeout(() => { if (id === "failed") return reject(new Error("Owned callback rejected")); resolve(grant(id)) }, 700)
            }) }
          },
        })
      }
      if (!input.fields) return
      editor.update("owned-form", (entry) => { entry.name = "Owned Form" })
      editor.method.update({ integrationID: "owned-form", method: { type: "oauth", id: "form", label: "Owned form", form: input.fields }, authorize: async (answer) => {
        await Bun.write("/sandbox/markers/form-answer.json", JSON.stringify(answer) + "\n")
        return { url: "http://127.0.0.1:49378/authorize", instructions: "Owned form fixture", mode: "auto", callback: Promise.resolve(grant("form")) }
      } })
    })
    return () => { server.stop(true) }
  },
}
