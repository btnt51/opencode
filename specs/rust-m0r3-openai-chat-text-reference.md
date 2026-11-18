# OpenAI Chat text request and response

TX01 records one contract for the public OpenAI Chat route. The request uses an explicit compatibility override for the historical wire shape. The constructed caller uses `maxTokensField: "max_tokens"` and `supportsStore: false`. The POST request includes the two messages, streaming with usage, temperature 0 and a 20-token output limit. These options describe the caller constructed for this reference.

The pinned recording contains two nonempty text deltas, `Hello` and `!`. An empty initial content field yields no text delta. The `stop` frame records the finish reason, and the next frame supplies usage. On `[DONE]`, framing ends and the contract closes the text block before emitting step-finish and finish. The expected result is `Hello!` with 22 input tokens and 2 output tokens. The complete usage object is retained under the OpenAI metadata key; cache-write and context token counts are absent.

The underlying wire recording is historical. The request lowering and decoded result are source-derived expectations. The reference covers one successful text witness with tools, errors, truncation, interruption and transport cleanup outside its scope.
