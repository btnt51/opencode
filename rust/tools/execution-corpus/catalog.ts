export const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
export type Lane = "sdk-http"
const rows = [
  [
    "G01",
    [
      ["admission", "one original enqueue/delivery/user identity"],
      ["completion", "one primary response, fixture answer and execution success"],
      ["reopen", "completed history survives graceful reopen without new primary"],
    ],
  ],
  [
    "G02",
    [
      [
        "requests",
        "gated first primary returns503 with x-should-retry:true; second returns fixture answer; exactly2 primary requests",
      ],
      [
        "step",
        "two step.started share generated assistantMessageID distinct from inputID; one step.ended; retry scheduled with attempt2/status503",
      ],
      ["ordering", "first start < retry scheduled < second start < ended < success"],
    ],
  ],
  [
    "G03",
    [
      [
        "kill",
        "SIGKILL actual SDK owner after first primary reaches provider, before response headers/body; actual exit status",
      ],
      [
        "recovery",
        "same database/profile reopens and completes automatically; exactly one synthetic metadata.notice=restart",
      ],
      ["identity", "original enqueue/delivery/user each occur once; inbox consumed"],
      ["terminal", "another reopen preserves success without extra primary/notices"],
    ],
  ],
] satisfies [string, [string, string][]][]
export const cases = rows.map(([id, clauses]) => ({
  id,
  clauses: clauses.map(([suffix, expectation]) => ({
    id: `${id}.${suffix}`,
    requirement: "M0G04",
    lane: "sdk-http" as const,
    expectation,
  })),
}))
export const description = {
  schema_version: 1,
  task: "execution-restart-corpus",
  baseline_commit: commit,
  cases,
  evidence_requirement: "M0G06",
}
