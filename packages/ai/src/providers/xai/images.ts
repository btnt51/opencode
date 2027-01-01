import { Auth } from "../../route/auth.js"
import { AuthOptions } from "../../route/auth-options.js"
import { HttpOptions } from "../../schema/index.js"
import { XAIImages, type XAIImageOptions } from "../../protocols/xai-images.js"
import type { ProviderPackage } from "../../provider-package.js"

export type Settings = ProviderPackage.Settings & XAIImageOptions & { readonly apiKey?: string | false }

export const model = (id: string, settings: Settings = {}) => {
  const {
    apiKey,
    accessToken: _accessToken,
    authToken: _authToken,
    baseURL,
    headers,
    body,
    provider: _,
    responseFormat,
    ...options
  } = settings
  return XAIImages.model({
    id,
    auth: apiKey === false ? Auth.none : AuthOptions.bearer({ apiKey }, "XAI_API_KEY"),
    baseURL,
    headers,
    http: HttpOptions.make({
      body: { response_format: responseFormat ?? "b64_json", ...options, ...body },
    }),
  })
}
