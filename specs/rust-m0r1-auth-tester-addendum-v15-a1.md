# Public tester addendum v1.5-A1

M0-R1-CLI-AUTH. Supplements public tester brief/annex v1.5. Contract remains
1.5; all AUTH01–AUTH06 expectations and completion gates remain mandatory.

Own only rust/e2e/tests/cli-auth/**. Return plan first. Do not launch applications
or tests; root runs from rust/e2e:
/usr/bin/python3 -I -B -m unittest discover -s tests/cli-auth -p 'test_*.py'

- AUTH05-ALIAS: E02 correct-password JSON list contains validated case-local
  credential A. If A binds validly to cred_example, expected connection ID is
  cred_example. {{credential:A}} denotes substitution, never literal CLI output.
  Accept otherwise valid generated IDs; reject mismatches or literal unresolved
  tokens. Preserve exact formatting, membership/order and alias evidence.
- AUTH06-ANCESTRY: v1.5 auxiliary process evidence establishes generation-aware
  ancestry to its referenced CLI/server actor. Accept multilevel chains with
  distinct child/owner generations. Reject orphan, cycle, missing intermediate
  generation and conflicting evidence. Matching PID alone is insufficient.
- AUTH06-AGGREGATION: a structurally usable report with malformed JSON in an early
  action and a later independent failure retains both failures, plus independently
  assessable cleanup failures. Identify applicable case/action IDs and categories;
  overall qualification fails. Invalid prerequisites cannot yield passing
  dependent checks. Entirely unparsable report documents may fail before actions.

Include synthetic positive/rejection examples. Existing evidence inputs and
required environment variables remain as in the primary public tester brief.
You are not alone in the workspace; preserve all other edits. Read only public
briefs/annex, owned tests and owned fixture inputs. No production inspection,
introspection, source searches, applications or test runs. Root executes checks.
