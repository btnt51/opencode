export const commit = "3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a"
export type Lane = "library" | "sdk-http" | "native-provider"
const rows: [string, Lane, [string, string, Lane?][]][] = [
  ["M0F01", "sdk-http", [["crud", "JSON primitives/object/array/null,replace/remove/reinsert/absent remove"], ["order", "ascending keys"], ["isolation", "separate Sessions"], ["reopen", "durable entries"], ["key", "invalid-key/unknown-Session status"], ["bytes", "262144 accepted/262145 rejected without mutation"]]],
  ["M0F02", "sdk-http", [["initial", "entry/builtin/discovered baseline"], ["changed", "A-to-B next-boundary chronology"], ["removed", "exact removal text"], ["unchanged", "no new entry delta"], ["reopen", "frozen chronology durable"], ["request-order", "actual public context order"]]],
  ["M0F03", "library", [["initial-blocked", "unavailable init fails"], ["retain", "prior value survives unavailable"], ["removed", "explicit removal differs"], ["hash-order", "canonical hashes,array/source order,duplicate rejection"], ["recovery", "available changed delta"], ["runner-gap", "project permission denial blocks initial delivery; same-item recovery once", "sdk-http"]]],
  ["M0F04", "native-provider", [["trigger", "Session trigger/checkpoint/reuse"], ["endpoint", "exported-AI endpoint/replacement/reuse"], ["epoch-success", "currentB baseline after success"], ["epoch-failure", "prior epoch after failure"], ["hook-summary", "labelled public summary override", "sdk-http"]]],
  ["M0F05", "sdk-http", [["latest-cutoff", "newest projected parent values despite older cutoff"], ["isolation", "copied entries/later mutations independent"]]],
  ["M0F06", "sdk-http", [["epoch", "earlier epoch retained"], ["destination", "destination AGENTS changes chronological"], ["reopen", "durable destination/chronology with stable routing"]]],
  ["M0F07", "sdk-http", [["stage-clear", "reversible without instruction reset"], ["commit-reset", "next request fresh current baseline"]]],
]
export const cases = rows.map(([id, lane, clauses]) => ({ id, clauses: clauses.map(([suffix, expectation, override]) => ({ id: `${id}.${suffix}`, requirement: id, lane: override ?? lane, expectation })) }))
export const description = { schema_version: 1, task: "instructions-corpus", baseline_commit: commit, cases, evidence_requirement: "M0F08" }
