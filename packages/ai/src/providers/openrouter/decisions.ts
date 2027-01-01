import { Auth } from "../../route/auth.js"
import { AuthOptions } from "../../route/auth-options.js"
import { HttpOptions } from "../../schema/index.js"
import { SystemOne } from "../../protocols/system-one.js"
import type { ProviderPackage } from "../../provider-package.js"

export type Settings = ProviderPackage.Settings & { readonly apiKey?: string | false }

export const model = (id: string, settings: Settings = {}) => {
  const {
    apiKey,
    accessToken: _accessToken,
    authToken: _authToken,
    baseURL,
    headers,
    body,
    provider: _,
    ...providerOptions
  } = settings
  const route = SystemOne.route.with({
    provider: "openrouter",
    endpoint: { baseURL: baseURL ?? "https://openrouter.ai/api/v1" },
    auth: apiKey === false ? Auth.none : AuthOptions.bearer({ apiKey }, "OPENROUTER_API_KEY"),
    headers,
    http: body === undefined ? undefined : HttpOptions.make({ body }),
  })
  return route.model({ id, compatibility: { mediaInput: "state" }, providerOptions })
}
