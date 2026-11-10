# M0-R1 lifecycle v1.5 — namespace lifetimes and elected generations

Analyst public clarification, R1L01–08. Existing paired briefs and public
contracts remain applicable; no producer, schema or CLI expectation changes.

Namespace identifiers must agree within each scenario. Numeric identifiers may
be recycled after a prior namespace lifetime ends. Across scenarios require
distinct controller (PID, start identity) generations, not globally unique
namespace inode numbers. Within-case namespace drift and reused controller
generations fail. Root separately proves fresh namespace creation and lifetimes
from captured controller/namespace-init generations, observed ancestry and
namespace membership, and frozen namespace-creation policy. Missing proof
prevents qualification.

Marker assertions target the registered/elected service. Resolve its namespace
PID to the measured host PID/start-identity generation, then verify that live
generation's marker. Separately recorded unregistered startup contenders remain
subject to ownership, settling, termination and cleanup requirements. One elected
service means one registered healthy generation owning the expected listener and
matching authenticated health. Extra elected services/listeners fail.

C04: compiled stop must end the original registered compiled generation, remove
its registration and remove its listener. The original registered source
generation remains alive, registered and healthy at its unchanged URL. The whole
live daemon-labelled process set need not equal the source singleton when
separately recorded unregistered transient contenders exist. This clarification
applies only to C04's generation comparison. L03/C03 explicit convergence and
direct-incumbent no-new-process requirements remain unchanged.

Independent positives and negatives must exercise recycled namespace identifiers
across distinct generations, within-case drift, duplicate controller generation,
registered marker selection with a transient contender, a wrong registered
marker, source preservation and compiled-generation termination in C04. Do not
globally filter transient processes out of convergence checks.

An immutable existing v1.5 capture may be replayed with a newly bound corrected
checker when all mandatory observation and freshness evidence is available.
Preserve the original failed validation. Root executes validation and physical
cleanup/freshness audits; tester owns only independent tests and static checks.
