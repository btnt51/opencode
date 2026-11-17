# Public clarification v1b — LOCAL01–06

Four scenarios/17 first-cycle oracle unchanged. Successful GET /api/provider/<id>:

```text
{location:{directory:<ownedCwd>,...},data:{id,name,activation,package,settings,...}}
```

Assert response.data.id/name/activation/package and response.data.settings.baseURL,
response.data.settings.provider,response.data.settings.apiKey. No intermediate
provider/request object. SUCCESS values: id lmstudio/ollama/vllm; names LM Studio/
Ollama/vLLM; activation enabled; package @opencode/ai/providers/openai-compatible;
settings.provider=id,apiKey="",baseURL exact configured <origin>/lm/v1,/ol/v1,/vl/v1.
These are included fields; retain other serialized fields without absence assertions.
Parse unknown responses at the public boundary,then use validated values; no casts
or production inspection. Negative scenarios check only owned-model absence in
contracted snapshots,not provider absence.
