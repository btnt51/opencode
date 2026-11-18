# M0.34.r03 public operation clarification v1.1

MSR01–06 and the [public brief v1.0](rust-m0r3-streaming-media-tester-brief-v1.0.md) continue to apply.

Import Auth and RequestExecutor from @opencode/ai/route. The public OpenAISpeech model input explicitly uses auth: Auth.none. Record firstEventAt during consumption and consumerCompletedAt after collection. Provide the client around the complete scoped operation. Write the lazy before-disposal marker before teardown, then write the after-disposal marker after settlement, including on a failed operation. Preserve the distinction between primary and cleanup errors. Finalize the receiver on all acquired paths.

The result oracle and all deadlines remain the same.
