# Public operation v1 — IAM, 16 случаев

Expected outcomes, не runtime PASS. Контракт IAM01–06.

## Публичная операция

Каждый case — fresh Bun child и собственный каталог. Origin — собственный
http://127.0.0.1 с ephemeral port. Общие factory options:
```ts
{auth: "sigv4", baseURL: origin, region: "us-west-2"}
```
Selectors:
```ts
AmazonBedrock.configure(options).model("amazon.nova-pro-v1:0") // BD
AmazonBedrockMantle.configure(options).responses("amazon.nova-pro-v1:0") // MR
AmazonBedrockMantle.configure(options).chat("amazon.nova-pro-v1:0") // MC
```
Для каждого:
```ts
const input: Auth.AuthInput = {
  request: {}, method: "POST", url: `${origin}/probe`, body: '{"iam":"probe"}',
  headers: Headers.fromInput({authorization: "OLD", "x-iam-keep": "KEEP"}),
}
const outcome = await Effect.runPromise(
  model.route.auth.apply(input).pipe(
    Effect.provideService(ConfigProvider.ConfigProvider,
      ConfigProvider.fromEnv({env: syntheticBindings})),
    Effect.result,
  ),
)
```
Effect.scoped и реальные scope-close markers обязательны. Generation, transport
и /probe не вызывать.

## Clean environment

Child получает только runtime/owned temporary paths и заданные case bindings.
AWS_SHARED_CREDENTIALS_FILE и AWS_CONFIG_FILE явно указывают на собственные
существующие files, по умолчанию пустые. AWS_EC2_METADATA_DISABLED=true.
HOME/APPDATA отсутствуют и не переназначаются. Остальные AWS/cloud/proxy/user
bindings отсутствуют, кроме явно заданных. Не задавать web identity, relative
container URI, credential process, SSO/login или реальные profiles. Environment
готов до factory construction; module-default provider objects не использовать.

## Synthetic inputs

STATIC — factory options дополнены:
```ts
credentials: {
  region: "eu-west-3",
  accessKeyId: "IAM_STATIC",
  secretAccessKey: "static-secret",
}
```
Process env также содержит AWS_BEARER_TOKEN_BEDROCK=IGNORED_BEARER,
AWS_ACCESS_KEY_ID=IAM_DISTRACTOR,AWS_SECRET_ACCESS_KEY=distractor-secret.
Выбирается static key; sigv4 исключает bearer. Signing scope region — configured
us-west-2, не credentials.region.

STATIC_SESSION — те же credentials плюс sessionToken:"IAM_STATIC_SESSION";
дополнительный credential env отсутствует.

ENV — credentials/profile отсутствуют; AWS_ACCESS_KEY_ID=IAM_ENV,
AWS_SECRET_ACCESS_KEY=env-secret,AWS_SESSION_TOKEN=IAM_ENV_SESSION,
AWS_BEARER_TOKEN_BEDROCK=IGNORED_BEARER.

PROFILE — factory profile:"iam-owned", credential env отсутствует. Own credentials:
```ini
[default]
aws_access_key_id = IAM_DISTRACTOR
aws_secret_access_key = default-secret

[iam-owned]
aws_access_key_id = IAM_PROFILE
aws_secret_access_key = profile-secret
aws_session_token = IAM_PROFILE_SESSION
```
Own config file пуст.

ECS — factory credentials/profile отсутствуют, оба файла пусты.
AWS_CONTAINER_CREDENTIALS_FULL_URI=<origin>/credentials,
AWS_CONTAINER_AUTHORIZATION_TOKEN=OWNED_CONTAINER_TOKEN.
Receiver принимает только GET /credentials без query, header
Authorization:OWNED_CONTAINER_TOKEN. HTTP200 JSON:
```json
{"AccessKeyId":"IAM_CONTAINER","SecretAccessKey":"container-secret","Token":"IAM_CONTAINER_SESSION","Expiration":"2099-01-01T00:00:00Z"}
```

EMPTY — credentials/profile и credential env отсутствуют, оба own file пусты,
EC2 metadata disabled.

INVALID_ECS — те же bindings/endpoint, что ECS; каждый HTTP200 возвращает:
```json
{"Code":"IAM_INVALID","Message":"missing credential fields"}
```
Ожидаются5requests внутри одной first-resolution operation: штатные retries/
fallback закреплённой зависимости, не повтор task/check. Не отключать их и не
останавливать case на ожидаемом invalid response.

## Public projections

SIGNED(key,token,service):
- Success;
- authorization имеет форму AWS4-HMAC-SHA256 Credential=<key>/<date>/us-west-2/<service>/aws4_request,
  SignedHeaders=<nonempty>, Signature=<64lowercasehex>;
- x-amz-date — YYYYMMDDTHHMMSSZ, date равно первым8символам;
- x-amz-security-token ровно token, либо отсутствует при token=null;
- x-iam-keep:KEEP, content-type:application/json;
- Authorization не OLD и не bearer.
Это credential-selection/signature-envelope observation, не remote validity или
полная cryptographic/wire parity.

AUTH_FAILURE: Failure,_tag AI.Error,reason._tag Authentication,
reason.message startsWith "AWS default credential chain failed: ".
Не читать/сохранять causes/stacks. Другой error либо Success — failure.

Plain headers для evidence: Object.fromEntries(Object.entries(outcome.success)),
без header.toJSON.

| ID | Selector/input | Projection | Credential requests |
| --- | --- | --- | ---: |
| BD_STATIC | BD/STATIC | SIGNED(IAM_STATIC,null,bedrock) | 0 |
| BD_STATIC_SESSION | BD/STATIC_SESSION | SIGNED(IAM_STATIC,IAM_STATIC_SESSION,bedrock) | 0 |
| BD_ENV | BD/ENV | SIGNED(IAM_ENV,IAM_ENV_SESSION,bedrock) | 0 |
| BD_PROFILE | BD/PROFILE | SIGNED(IAM_PROFILE,IAM_PROFILE_SESSION,bedrock) | 0 |
| BD_ECS | BD/ECS | SIGNED(IAM_CONTAINER,IAM_CONTAINER_SESSION,bedrock) | 1 |
| BD_EMPTY | BD/EMPTY | AUTH_FAILURE | 0 |
| BD_INVALID_ECS | BD/INVALID_ECS | AUTH_FAILURE | 5 |
| MR_STATIC | MR/STATIC | SIGNED(IAM_STATIC,null,bedrock-mantle) | 0 |
| MR_STATIC_SESSION | MR/STATIC_SESSION | SIGNED(IAM_STATIC,IAM_STATIC_SESSION,bedrock-mantle) | 0 |
| MR_ENV | MR/ENV | SIGNED(IAM_ENV,IAM_ENV_SESSION,bedrock-mantle) | 0 |
| MR_PROFILE | MR/PROFILE | SIGNED(IAM_PROFILE,IAM_PROFILE_SESSION,bedrock-mantle) | 0 |
| MR_ECS | MR/ECS | SIGNED(IAM_CONTAINER,IAM_CONTAINER_SESSION,bedrock-mantle) | 1 |
| MR_EMPTY | MR/EMPTY | AUTH_FAILURE | 0 |
| MR_INVALID_ECS | MR/INVALID_ECS | AUTH_FAILURE | 5 |
| MC_STATIC | MC/STATIC | SIGNED(IAM_STATIC,null,bedrock-mantle) | 0 |
| MC_ECS | MC/ECS | SIGNED(IAM_CONTAINER,IAM_CONTAINER_SESSION,bedrock-mantle) | 1 |

Итого16cases,13credentialrequests,0modelrequests. Другие path/method/query/
destination — failure.

## Operation, evidence и cleanup

Coordinator создаёт private user/mount/PID/network namespaces и передаёт
DR_HOST_NS_USER/MNT/PID/NET. Launcher проверяет differing IDs и /proc/1/ns/pid.
До assertions сохранить raw ip -j link show,ip -j address show,
ip -j -4 route show table all,ip -j -6 route show table all.
Только UPlo,IPv4 127/8,IPv6 ::1/128; routesdevlo,default/остальные запрещены;
loopback broadcast разрешён.

Fresh child на case; input hash,ID,projection/expected иcaptures до assertions.
Scope-close start перед реальным закрытием Effect.scoped,end после settlement;
enforced10s,не whole auth duration. Числовой port сохранить до stop; послеstop(true)
реальный TCP ECONNREFUSED на том же port с timestamps до childexit.

Native≤180s,parent setup/run/cleanup≤210s реально обеспечены. Signals приводят к
bounded owned process group reap/root cleanup; удаление root выполняется ипри
прежней cleanup failure. Operation failure и cleanup failures отдельно.
Persistent evidence вне удаляемых roots, включая failed setup/partial proof.

Own real-tempdir regression prior-cleanup-failure обязателен. Разрешено использовать
публичный [finalize_root_cleanup contract](rust-m0r2-vertex-adc-tester-supplement-v6.md),
реализовав его в собственном launcher и вызывая тот же путь из actual finally.
ADC source читать нельзя.

Readiness --check --attempt1 вне isolation: Python AST и own-input TS parse:
```bash
/home/btnt51/.bun/bin/bun -e 'new Bun.Transpiler({loader:"ts"}).transformSync(await Bun.file("runner.ts").text())'
```
Сохранить stdout/stderr/exit/hashes до failure. Immutable manifest, actual run
reuse только matchingcompletePASS. Failed/incomplete evidence не перезаписывать.
