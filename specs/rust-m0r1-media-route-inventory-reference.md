# Media route declaration inventory

M0.34.r01 / story1-012 enumerates the pinned Original media route declarations using accepted M0.31 source closeout. There are 23 media identities in22 implementation modules: six inline, eight stream and nine queued; ten image, five speech, four transcription and four video. The inventory preserves public protocol exports, adapter/provider identities and model factories without importing or executing them.

Each row accounts for the default deployment base URL and initial/status/result/cancel addressing slots. Literal defaults, dynamic formulas and absent declarations remain distinct. Explicit ModelInput.baseURL overrides a declared default. Meta image construction requires a caller base URL. Queued follow-ups can use absolute token-issued URLs or relative paths resolved against the deployment.

Declared actions follow MediaProtocol: inline body/response conversion; streamed body/framing/state/step/finish; queued serializable token/start/status/result with optional preparation/cancellation. Fal image and video identities share a queued helper. An absent cancel declaration says nothing about whether the remote service could cancel through another API. Unsupported-field lists identify common fields the adapter cannot lower, rather than provider-wide capability judgments.

Stability generation and upscale remain two identities in one implementation module. Generation is inline; the public upscale factory fixes creative and uses the queued creative-upscale path. A comment about other service offerings creates no additional route or kind switch.

The expected projection freezes after independent source review and before the candidate publication. Public QA receives approved data and hashes, not source execution access. All evidence remains K. Inline execution witnesses belong to M0.34.r02, stream framing/end/cancel to r03 and queued effects/restart/lifecycle to r04. No new Original execution or runtime tests are needed for this enumeration; whole M0.34/M0/Epic acceptance remains false.
