# Gemini usage, cache and reasoning

This witness projects a pinned synthetic Gemini fixture with separate reasoning and text blocks. The expected reasoning is `thinking` and the visible output is `Hello!`.

The provider usage reports five prompt tokens, two candidate tokens, one reasoning token, one cache-read token and seven total tokens. The normalized contract counts three inclusive output tokens and four noncached input tokens. It preserves the reported total of seven and the original Google usage object. Cache-write and context token fields are absent.

The raw `STOP` reason maps to `stop`, and the later usage frame supplies the usage carried by the terminal events. Fixture framing appends `[DONE]`, which the decoder drops before finalizing on normal stream completion.

This case documents source behavior with synthetic inputs. Actual provider behavior, physical cache hits, measured token use, interruption and cleanup are outside the qualification.
