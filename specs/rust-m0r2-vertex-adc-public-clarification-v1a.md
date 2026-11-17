# Public clarification v1a — ROOT_CUSTOM

ADC01–06 иoracle неизменны. Несуществующий собственный ADC path задан до construction.

```ts
const model = GoogleVertex.configure({
  project: "adc-project",
  baseURL: origin,
  location: "us-central1",
  auth: Auth.headers({ "x-adc-auth": "CUSTOM" }),
}).model("gemini-2.5-flash")
const input: Auth.AuthInput = {
  request: {}, method: "POST", url: `${origin}/probe`, body: "",
  headers: Headers.fromInput({authorization: "OLD", "x-adc-keep": "KEEP"}),
}
const operation = model.route.auth.apply(input)
```

Выполнить operation с тем же Effect.result/synthetic ConfigProvider. Ожидаются
Success,три заданных header и0requests.
