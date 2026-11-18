import copy

FACETS=['text.request','text.response','tools.call','tools.result','usage','cache','reasoning','provider.error','continuation','stream.eof','stream.cancel']
OWNERS=['M0.33.r02','M0.33.r02','M0.33.r03','M0.33.r03','M0.33.r04','M0.33.r04','M0.33.r04','M0.33.r05','M0.33.r05','M0.33.r06','M0.33.r06']
# Independently source-derived semantic tables supplied by analyst, PI v2/v2a.
# Ten foundation rows in FACETS order; native cancellation is transport-owned.
TABLES={
'openai-chat':[
 'Common system/message text and generation options lower to Chat messages/body; structured content is retained where required. Request construction does not establish model acceptance.',
 'Choice deltas produce text lifecycle events; parser retains finish reason/usage and closes accumulated content.',
 'Function definitions/choice and assistant calls lower to tools/tool_calls; streamed fragments accumulate by identity/index. Filtering/truncation does not turn incomplete pending calls into completed calls.',
 'Tool-result history lowers to role-tool messages associated with call IDs and converted result content.',
 'prompt_tokens/completion_tokens are inclusive totals; noncached input subtracts cache-read/write subsets. Common total-token handling and raw provider usage metadata are retained.',
 'Request cache-key lowering depends on request/cache compatibility; per-part cache control requires an enabled callback. Read precedence is details.cached_tokens, prompt_cache_hit_tokens, top-level cached_tokens; write uses details.cache_write_tokens.',
 'Supported reasoning replay/delta fields map to reasoning lifecycle/metadata. reasoning_effort uses resolved options; completion_tokens_details.reasoning_tokens supplies the numeric subset.',
 'Provider-error events, schema failures and invalid parser state map to AI errors separately from transport HTTP failures; missing pending call identity/name may fail parsing.',
 'Assistant/tool/reasoning history and supported metadata are lowered for replay under compatibility rules; this is not a universal opaque resume token.',
 '[DONE] is terminal; normal completion appends finishEvents.'
],
'anthropic-messages':[
 'Common system/messages lower to Anthropic system/content blocks and generation/body fields.',
 'Message/content-block events translate text lifecycle and message completion.',
 'Supported function/native declarations and tool_choice lower through explicit branches; tool_use blocks/deltas produce common tool events.',
 'Tool-result history becomes tool_result blocks with call pairing, error indication and content conversion.',
 'Reported noncached input, cache read/write and output are summed across iterations; inclusive input is their sum. contextTokens is present only when the final iteration has type message; message-start/delta usage merges.',
 'Explicit cache breakpoints use bounded cache-control lowering; read/write usage remains separate.',
 'Thinking/signature/redacted blocks and saved metadata replay are handled; iteration output_tokens_details.thinking_tokens supplies thinking usage.',
 'Provider error events and invalid content/state sequences become AI errors; transport errors retain separate ownership.',
 'Supported thinking signatures, compaction/history blocks are replayed under their block contracts.',
 'No protocol terminal predicate or onHalt hook is declared; finish/providerError must arise from parsed events.'
],
'gemini':[
 'Messages lower to contents/parts, system text to systemInstruction and generation options to generationConfig.',
 'Candidate parts produce text/reasoning/tool lifecycle; parser records candidate finish reason and prompt feedback.',
 'Supported function declarations/functionCallingConfig lower with tools; functionCall parts produce common calls.',
 'Results lower to functionResponse history with supported content conversion.',
 'promptTokenCount is inclusive input. Visible output is candidatesTokenCount; inclusive output adds thoughtsTokenCount only when the visible count exists. Total follows common handling.',
 'cachedContent is forwarded; cachedContentTokenCount is the cache-read subset subtracted from prompt total.',
 'Normalized thinkingConfig defaults includeThoughts true when config exists; thought parts/signatures map to metadata and thoughtsTokenCount supplies reasoning usage.',
 'Malformed frame/parser failures and transport failures remain separate. Blocked prompt feedback participates in finish-reason handling rather than an assumed top-level error event.',
 'Replay uses supported history and thought signatures, including the explicit Gemini3 function-call signature fallback.',
 'onHalt invokes finish; it emits no completion when neither finish reason nor usage exists.'
],
'bedrock-converse':[
 'System/messages lower to Converse content/system and inferenceConfig.',
 'AWS event-stream message/content blocks map common lifecycle; stop reason and usage accumulate separately.',
 'Supported tools/choices lower to toolConfig; native none choice is omitted while definitions remain. toolUse start/delta/stop produce common calls.',
 'Results lower to toolResult blocks with converted content/status and call identity.',
 'Inclusive input sums inputTokens, cacheReadInputTokens and cacheWriteInputTokens; noncached input is inputTokens. Output/total are mapped separately.',
 'Positional cachePoint lowering honors the breakpoint cap and warns when excess points are dropped; read/write counters remain separate.',
 'reasoningContent text/signature/redacted metadata maps and replays; invalid redacted base64 may fail. This mapper derives no numeric reasoning-token count.',
 'AWS exception frames become classified AI errors; malformed stop reasons and invalid parser/content states can fail separately.',
 'Replay preserves supported reasoning signatures/redacted content and tool-result pairing in messages.',
 'onHalt emits finish only after a stop reason was accumulated; selected framing is AWS event stream.'
],
'mistral-chat':[
 'Common history/generation lowers to Mistral chat messages/body.',
 'Text/content deltas produce lifecycle; parser accumulates finish/usage and closes fragments.',
 'Function tools/choice and streamed fragments use tool state with identity/name validation.',
 'Tool-result history preserves call pairing through Mistral tool-ID conversion.',
 'prompt_tokens/completion_tokens map to common usage; cached input is subtracted and totals/raw metadata retained.',
 'prompt_cache_key is omitted for cache none. Read precedence is num_cached_tokens, prompt_tokens_details.cached_tokens, prompt_token_details.cached_tokens; clamp to [0,prompt_tokens], absent if either component is missing.',
 'Thinking/reasoning blocks map to reasoning lifecycle; supplied reasoning_effort is forwarded. Numeric reasoning-token usage is not invented.',
 'Event errors and error/network_error finish reasons become classified errors; incomplete tool-name state may fail.',
 'Assistant/tool/reasoning history uses declared message conversion and call pairing; no universal opaque cursor is established.',
 '[DONE] is terminal; finishEvents performs the normal flush.'
],
'open-responses':[
 'Common conversation lowers to Responses input items; generation/options lower through the selected adapter.',
 'Normalized output-item/text events map lifecycle; terminal response snapshots can recover supported completed items.',
 'Function/allowed-tool choice and input fragments map common calls; the adapter controls native hosted tools.',
 'Results lower to function_call_output or adapter-supported hosted history.',
 'input_tokens/output_tokens are inclusive; cache-read/write subsets derive noncached input; reasoning subset, totals and raw metadata are retained.',
 'Prompt cache-key lowering is conditional; input-token detail cached/write counters map separately.',
 'Supported reasoning/encrypted history and summary/delta/done events map reasoning lifecycle and metadata.',
 'response.failed/error use providerFailure; malformed identity/state produces event errors. Top-level details take precedence over nested error fields.',
 'Canonical history, function results and supported reasoning/compaction items replay; recovery after emitted output has explicit constraints.',
 'Declared terminal events drive takeUntil; completed/incomplete/failed/error handling is explicit; no onHalt hook is declared.'
]}
GUARD=[
 'Native Route applies a declared protocol terminal predicate when present.',
 'Optional onHalt output is appended through normal Stream.concat, not an interruption finalizer.',
 'The shared terminal-event guard accepts finish or providerError; normal end without either fails incompleteStreamError and events after a terminal event fail the guard.'
]
CANCEL=[
 'Cancellation belongs to the selected transport/executor execution stream and resource scope, not a Protocol.cancel method.',
 'HTTP frames consume the response stream; selected WebSocket paths own their abort/channel lifecycle.',
 'Source inspection does not establish physical upstream cancellation, bounded cleanup timing or observed resource release.'
]
BRIDGE=[
 'Common requests become LanguageModelV3 call options/prompt; provider options are namespaced for the selected package.',
 'SDK text start/delta/end parts map to common text lifecycle.',
 'SDK function tools/choice and tool-input/call parts are adapted.',
 'Result history becomes SDK tool-role results; supported returned tool-result parts are mapped.',
 'SDK finish totals/breakdowns map to usage; total is computed only when both totals exist.',
 'SDK inputTokens.cacheRead/cacheWrite/noCache map to usage; provider-option cache semantics remain delegated.',
 'Reasoning prompt metadata and start/delta/end parts are adapted; outputTokens.reasoning supplies the count.',
 'doStream rejection/read errors map through llmError; SDK error parts use common error conversion.',
 'Common history/provider metadata are adapted; SDK/vendor continuation semantics remain delegated.',
 'Reader consumes SDK parts including SDK finish; this custom path does not automatically inherit the native Route terminal guard.',
 'Stream.fromReadableStream integrates the reader. This language.doStream(options) call injects no explicit abortSignal; physical upstream cancellation remains delegated and unobserved.'
]
PARENTS={**dict.fromkeys(['alibaba-chat','groq-chat','minimax-chat','moonshot-chat','openrouter-chat','zai-chat'],'openai-chat'),**dict.fromkeys(['alibaba-messages','meta-messages','zai-messages'],'anthropic-messages'),**dict.fromkeys(['alibaba-responses','meta-responses','openai-responses','xai-responses'],'open-responses')}
DELTAS={
 'alibaba-chat':{'text.request':'Adds Alibaba thinking controls, tool_stream, parallel override, repetition/top-k/format/search options.','reasoning':'Alibaba thinking fields supplement the parent lowering.','tools.call':'Explicit parallel-tool setting overrides derived inverse disableParallelToolUse.'},
 'alibaba-messages':dict.fromkeys(['text.request','reasoning'],'Removes parent thinking before parent conversion, then applies Alibaba thinking shape permitting enabled thinking without the parent mandatory budget.'),
 'alibaba-responses':{'text.request':'Adapter adds enable_thinking, previous_response_id and conversation controls.','text.response':'Hosted web search/code interpreter and validated web_extractor completed items use Alibaba hosted-tool mapping.','tools.call':'Named function selection becomes allowed_tools; Alibaba native tools are validated and hosted events mapped.','tools.result':'Alibaba hosted-tool completed items use the adapter mapping.','continuation':'Explicit previous_response_id/conversation controls supplement replay history.','reasoning':'enable_thinking is forwarded.'},
 'groq-chat':dict.fromkeys(['text.request','reasoning'],'Non-openai/gpt-oss models receive reasoning_format parsed; gpt-oss omits that and may forward include_reasoning. parallel_tool_calls/service_tier/user are forwarded.'),
 'minimax-chat':dict.fromkeys(['text.request','reasoning'],'Adds MiniMax thinking and reasoning_split; reasoning_split defaults true.'),
 'moonshot-chat':dict.fromkeys(['text.request','reasoning'],'Appends the Moonshot thinking body option.'),
 'openrouter-chat':{'text.request':'Adds OpenRouter fields and usage/include control.','cache':'Per-call cache callback limits explicit breakpoints to four and maps supported one-hour TTL.','reasoning':'Clears assistant reasoning_content/reasoning_text; retains reasoning only with reasoning_details and preserves supported metadata.','continuation':'Assistant replay clears scalar reasoning fields and retains supported reasoning_details metadata.'},
 'meta-messages':dict.fromkeys(['text.request','tools.call'],'Flattens Meta tools and converts web_search; search_context_size explicitly raises invalid request. This narrow option rejection does not make the tools facet unsupported.'),
 'meta-responses':{'text.request':'Uses Meta body/tool adapter.','tools.call':'Meta native tool conversion and completed-item tracking supplement parent calls.','text.response':'Completed-item tracking avoids duplicates, recovers terminal-only items and retains annotations on text-end.','reasoning':'Wrapper completed-item recovery complements the inherited reasoning parser.','continuation':'Completed-item recovery/deduplication extends parent history and terminal snapshot behavior.'},
 'zai-chat':{'text.request':'Adds thinking/do_sample/response_format/request_id/user_id.','reasoning':'Forwards thinking.clear_thinking.','continuation':'Forwards thinking.clear_thinking in request options.','tools.call':'Explicit toolStream wins; otherwise tool_stream defaults true only with tools and case-insensitive model pattern ^glm-(?:4\\.[67]|5(?:[.-]|$)).'},
 'zai-messages':dict.fromkeys(['text.request','reasoning'],'Removes parent thinking before parent conversion; appends ZAI thinking without the parent mandatory budget.'),
 'openai-responses':{'text.request':'Adds OpenAI tool/body/context_management fields and conditionally supported effort updates.','tools.call':'OpenAI hosted-tool vocabulary and allowed choice handling extend the adapter.','tools.result':'OpenAI hosted-tool result vocabulary extends inherited conversion.','reasoning':'Adds reasoning_text delta/summary variants and hosted events.','continuation':'Supports encrypted reasoning/compaction history; checkpoint triggering remains a separate operation/variant.'},
 'xai-responses':{'text.request':'Explicit contextManagement rejects automatic in-band compaction; explicit LLMClient.compact is a separate operation.','provider.error':'contextManagement request validation rejects automatic in-band compaction before stream execution.','continuation':'Automatic in-band contextManagement is rejected; separate explicit compaction is not the same control.','tools.call':'xAI hosted web/x/file search, code interpreter, image generation and MCP completed-item vocabulary extend the adapter.','tools.result':'xAI hosted completed-item result vocabulary supplements the adapter.','text.response':'xAI hosted completed-item vocabulary supplements parent output handling.'}
}

def build_cells(pref,ref,providerref):
    result=[]; bykey={}
    transport=[ref('packages/ai/src/'+x+'.ts') for x in ['route/client','route/executor','route/transport/http','route/transport/websocket','route/transport/websocket-channel']]
    for name,rows in TABLES.items():
        for i,facet in enumerate(FACETS):
            facts=[rows[i]] if i<10 else CANCEL.copy()
            if i==9: facts+=GUARD
            condition=[] if i in [0,1,7] else ['Corresponding supported options, history, events or usage fields are supplied.']
            if i==9: condition=['The selected native stream reaches normal completion.']
            if i==10: condition=['A native route selects the relevant transport/executor.','The consumer interrupts or closes that execution stream.']
            cell={'protocol_id':'protocol:'+name,'facet':facet,'status':'known' if i in [0,1,7] else 'conditional','derivation':'transport' if i==10 else 'direct','facts':facts,'conditions':condition,'reason':None,'inherits_from':None,'question_id':None,'owner':OWNERS[i],'source_refs':[pref(name)]+(transport if i in [9,10] else []),'runtime_refs':[]}
            result.append(cell); bykey[(name,facet)]=cell
    for i,facet in enumerate(FACETS):
        cell={'protocol_id':'protocol:ai-sdk','facet':facet,'status':'conditional','derivation':'delegated','facts':[BRIDGE[i]],'conditions':['A compatible selected external LanguageModelV3 supplies or accepts the corresponding SDK contract.'] if i<9 else ['The consumer reaches the corresponding normal-end or interruption path of the SDK-backed readable stream.'],'reason':None,'inherits_from':None,'question_id':None,'owner':OWNERS[i],'source_refs':[ref('packages/core/src/aisdk.ts')],'runtime_refs':[]}
        result.append(cell)
    local={'groq-chat':'groq','minimax-chat':'minimax','moonshot-chat':'moonshot','openrouter-chat':'openrouter'}
    for name,parent in PARENTS.items():
        wrapper=providerref(local[name]) if name in local else pref(name)
        for facet in FACETS:
            cell=copy.deepcopy(bykey[(parent,facet)]);cell['protocol_id']='protocol:'+name
            cell['source_refs']=list(dict.fromkeys(cell['source_refs']+[wrapper]))
            if facet=='stream.cancel': pass
            elif facet in DELTAS[name]:
                cell['derivation']='direct';cell['inherits_from']=None;cell['facts'].append(DELTAS[name][facet])
            else:
                cell['derivation']='inherited';cell['inherits_from']='protocol:'+parent+'#'+facet
            if facet=='provider.error': cell['facts'].append('Wrapper body/option validation remains applicable before the inherited stream error path.')
            result.append(cell)
    return result
