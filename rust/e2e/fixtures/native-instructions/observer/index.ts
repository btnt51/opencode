import { appendFile } from "node:fs/promises"

const record = (value: unknown) => appendFile(process.env.OPENCODE_NI_OBSERVATIONS!, JSON.stringify(value) + "\n")

export default {
  id: "fixture.startup-observer",
  async setup(ctx: any) {
    const registrations = []
    registrations.push(await ctx.session.hook("context", (event: unknown) => record({ hook: "context", event })))
    registrations.push(await ctx.session.hook("model.request", (event: any) => record({ hook: "model.request", event: { sessionID: event.sessionID, agent: event.agent, model: event.model, kind: event.kind, baseURL: event.baseURL } })))
    registrations.push(await ctx.session.hook("http.request", async (event: any) => record({ hook: "http.request", sessionID: event.sessionID, agent: event.agent, model: event.model, kind: event.kind, method: event.request.method, url: event.request.url, body: await event.request.clone().text() })))
    registrations.push(await ctx.session.hook("retry", (event: unknown) => record({ hook: "retry", event })))
    return async () => { for (const registration of registrations.reverse()) await registration.dispose() }
  },
}
