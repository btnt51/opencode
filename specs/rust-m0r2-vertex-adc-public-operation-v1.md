# Public operation v1 — 16 случаев ADC

Приложение к обоим ADC01–06 briefs. Expected outcomes не являются наблюдениями.

## Общие inputs и операция

Каждый случай — отдельный fresh child и собственный каталог. Origin — свой
http://127.0.0.1 с ephemeral port. До factory construction задать GCE_METADATA_HOST
равным 127.0.0.1:port, METADATA_SERVER_DETECTION=assume-present.
Остальные Google/cloud bindings отсутствуют, кроме указанного GOOGLE_APPLICATION_CREDENTIALS.
HOME/APPDATA отсутствуют в переданном environment, не переназначаются.
Assume-present квалифицирует owned metadata boundary, не platform autodetection.

Factory options: `{project:"adc-project",baseURL:origin,location:"us-central1"}`.
Root selector `.model("gemini-2.5-flash")`, children `.model("adc-model")`.
apiKey/accessToken/auth не задаются, кроме CUSTOM.

```ts
const input: Auth.AuthInput = {
  request: {}, method: "POST", url: `${origin}/probe`, body: "",
  headers: Headers.fromInput({authorization: "OLD", "x-adc-keep": "KEEP"}),
}
const outcome = await Effect.runPromise(
  model.route.auth.apply(input).pipe(
    Effect.provideService(ConfigProvider.ConfigProvider,
      ConfigProvider.fromEnv({env: syntheticBindings})),
    Effect.result,
  ),
)
```

Использовать Effect.scoped и timing markers вокруг фактического scope closure;
end фиксировать после settlement. Generation и /probe не вызывать.

## F — собственный external-account ADC file

GOOGLE_APPLICATION_CREDENTIALS указывает на собственный JSON. Subject file содержит
ровно ADC_SUBJECT.

```json
{
  "type": "external_account",
  "audience": "//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr",
  "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
  "token_url": "<origin>/sts",
  "credential_source": {"file": "<owned-subject-file>", "format": {"type": "text"}}
}
```

Receiver /sts принимает POST form-urlencoded. Проверить поля:
- grant_type: urn:ietf:params:oauth:grant-type:token-exchange;
- audience: тот же audience;
- requested_token_type: urn:ietf:params:oauth:token-type:access_token;
- subject_token_type: urn:ietf:params:oauth:token-type:jwt;
- subject_token: ADC_SUBJECT;
- scope: https://www.googleapis.com/auth/cloud-platform.

Обычный ответ HTTP200:
```json
{"access_token":"ADC_TOKEN","token_type":"Bearer","expires_in":3600,"issued_token_type":"urn:ietf:params:oauth:token-type:access_token"}
```

## M — owned metadata

GOOGLE_APPLICATION_CREDENTIALS отсутствует. Receiver принимает GET
/computeMetadata/v1/instance/service-accounts/default/token, query
scopes=https://www.googleapis.com/auth/cloud-platform, request header
Metadata-Flavor:Google. Ответ с тем же header. Обычный HTTP200 JSON:
```json
{"access_token":"ADC_METADATA","token_type":"Bearer","expires_in":3600}
```

## Exact projections и case matrix

- TOKEN: Success, headers ровно `{authorization:"Bearer ADC_TOKEN","x-adc-keep":"KEEP"}`.
- METADATA: Success, headers ровно `{authorization:"Bearer ADC_METADATA","x-adc-keep":"KEEP"}`.
- MISSING: Failure `_tag:"MissingCredentialError"`, source
  `Google Application Default Credentials`, message
  `Missing auth credential: Google Application Default Credentials`.
- CUSTOM: Success, headers ровно
  `{authorization:"OLD","x-adc-keep":"KEEP","x-adc-auth":"CUSTOM"}`.

| ID | Facade/input | Receiver response | Projection | Requests |
| --- | --- | --- | --- | ---: |
| ROOT_FILE_OK | Root,F | ordinary STS200 | TOKEN | 1 |
| CHAT_FILE_OK | Chat,F | ordinary STS200 | TOKEN | 1 |
| MESSAGES_FILE_OK | Messages,F | ordinary STS200 | TOKEN | 1 |
| RESPONSES_FILE_OK | Responses,F | ordinary STS200 | TOKEN | 1 |
| ROOT_FILE_MISSING | Root,ADC path nonexistent | none | MISSING | 0 |
| CHAT_FILE_MISSING | Chat,same | none | MISSING | 0 |
| MESSAGES_FILE_MISSING | Messages,same | none | MISSING | 0 |
| RESPONSES_FILE_MISSING | Responses,same | none | MISSING | 0 |
| ROOT_FILE_EMPTY | Root,F | STS200,access_token empty | MISSING | 1 |
| ROOT_FILE_REJECT | Root,F | HTTP400 JSON error invalid_grant,error_description ADC_REJECT | MISSING | 1 |
| ROOT_FILE_MALFORMED | Root,own file text `{` | none | MISSING | 0 |
| ROOT_FILE_TYPE | Root,own JSON `{"type":"adc-unsupported"}` | none | MISSING | 0 |
| ROOT_METADATA_OK | Root,M | ordinary metadata200 | METADATA | 1 |
| ROOT_METADATA_EMPTY | Root,M | metadata200,access_token empty | MISSING | 1 |
| ROOT_METADATA_MISSING | Root,M | HTTP404 `{"error":"ADC_MISSING"}` | MISSING | 1 |
| ROOT_CUSTOM | Root,ADC path nonexistent,auth Auth.headers({"x-adc-auth":"CUSTOM"}) | none | CUSTOM | 0 |

Итого16cases,9loopbackrequests. Остальные пути/методы/внешние обращения запрещены,
unexpected request — failure. LLM requests отсутствуют.

На каждом случае сохранить ID, plain projection/expected, HTTP method/path/query,
необходимые synthetic fields и capture count, затем assertions. Сохранить actual
scope close timing, receiver stop/TCP refusal до child exit. Parent фиксирует
child exit/reap и удаление только owned roots. Первый failed setup/assertion/cleanup
останавливает операцию; expected MISSING не является failed gate.
