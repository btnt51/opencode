# OpenAI Chat tool call and result

TC01 records two interactions from one pinned wire recording. Its constructed caller uses the explicit compatibility settings `maxTokensField: "max_tokens"`, `supportsStore: false` and `supportsStrictMode: false`. These settings give both POST requests the recorded generation fields and tool declaration.

The first response supplies the `get_weather` call ID `call_tyZNHs2AudCbG4XJUEmX5Waw` and five argument fragments. The source contract assembles them into `{"city":"Paris"}`, closes the tool input, then publishes the completed call and terminal reason `tool_calls`. The expected usage is 64 input and 14 output tokens, 78 total.

The second request carries that same ID in assistant history and in the subsequent tool message. The supplied result is `{"temperature":22,"condition":"sunny"}`. The fourteen recorded fragments yield “The weather in Paris is sunny with a temperature of 22°C.” The expected terminal reason is `stop`, with 96 input and 15 output tokens, 111 total. Usage is recorded separately for each interaction.

Raw wire evidence is historical. Decoded results are source-derived documentary projections. The witness treats tool output as caller-provided data and covers its wire representation. Actual tool execution, permissions, orchestration, cancellation and resource cleanup remain outside this result.
