# Public tester supplement v5 — IAM01–06

All16cases and13credentialrequests unchanged. Exercise the actual launcher's setup
and finalization with a real temporary owned root. Create a regular-file collision
where setup needs a directory or child file. Require structured setup failure,
zero SDK children, bounded cleanup, removed owned root and evidence outside it.
Setup error stays primary; cleanup results separate. Use the same setup/finalizer
as normal execution, exposed by a narrow owned-launcher callable if needed. Do not
substitute filesystem functions or SDK behavior. A failure before root allocation
must be structured without claiming deletion of a root never allocated.

Call the actual route validator with finite records:

| Recorded family/destination/device | Expected |
| --- | --- |
| IPv4 127.0.0.0/8, lo | Accept |
| IPv4 127.0.0.1/32, lo | Accept |
| IPv4 broadcast 127.255.255.255/32, lo | Accept |
| IPv6 ::1/128, lo | Accept |
| IPv4 10.0.0.0/8, lo | Reject |
| IPv4 0.0.0.0/0 or default | Reject |
| IPv6 ::/0 or ff00::/8, lo | Reject |
| Allowed destination, another device | Reject |
| Malformed destination or recorded-family mismatch | Reject |

Keep raw proofs before validation. Invalid proof prevents all target children.
Run own Python regressions, then current readiness. Reuse native/strict receipts
only with exact matching covered inputs. Keep immutable evidence, bounded deadlines,
unconditional finalization and first-failed-gate STOP. Next reserved attempt5.
