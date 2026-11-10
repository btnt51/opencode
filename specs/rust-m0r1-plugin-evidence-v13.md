# Public evidence annex v1.3 — M0-R1-CLI-PLUGIN

Amends v1.1/v1.2 only below. R1P01–08, fixture inputs, CLI behavior, raw report
schema_version1/task,36cases/65captures unchanged. Bindings.contract_version is
now literal "1.3". Existing required fields remain; insert shared_cleanup AFTER
cases and BEFORE complete. No new app invocation or scenario.

## Shared cleanup

Report cleanup process/path namespace_id is nonempty string OR null. Nonnull
identifies owning case namespace. Null identifies genuine globally owned controls,
source/projection/state or shared resources; never unknown/unaudited ownership.
Do not drop resources or invent case assignments.

Required Bindings.shared_cleanup ordered fields:

```text
{processes:{host:Gen,gone:boolean,reaped:boolean|null}[],
 paths:{path:absolute,absent:boolean}[],complete:boolean,evidence_ids:string[]}
```

NO namespace_gone field for shared cleanup. All reported null-scoped records join
shared proof. All nonnull-scoped records join owning case proof. Captured CLI/run
operation mappings remain case-owned and mandatory, never reassigned to shared
to avoid validation. Match full host generation, not PID. Require gone/absent/
complete true; existing waitability/reaping rules apply. Referenced cleanup
artifact IDs exist and bytes match hashes. Every case and shared audit must pass
before top-level complete=true.

Preflight cases=[]; shared cleanup can be nonempty and must pass. Root externally
audits ALL discovered owned resources, including omissions from both report and
bindings. Data-only joins are not independent physical proof.

## Admission and activation

C01/C02 and other add-only captures may have absent setup markers: admission does
not itself require activation. Validate every PRESENT server/dual marker against
frozen ID/options/symbolic a-b revision/canonical bytes. Require markers following
actual list/check/update inventory/loading. Configuration-preservation checks
must allow legitimate marker changes separately from configuration.

## Closed observation coverage

Inventory capture argv selects plugin list/check/update. For EACH inventory
capture require EXACTLY ONE MarkerObservation per declared valid server/dual
package with nonnull ID, including local server plugins. Selection of another
target does not remove this duty: inventory loads configured server plugins.

ID is CAPTURE_ID + "-marker-" + PACKAGE_KEY (e.g. K02-03-marker-S). Existing
MarkerObservation required field order/types remain. Namespace/case matches
capture; path is package's declared server marker path. Expected digest hashes
canonical marker bytes with frozen ID/options/applicable revision label:
ordinary/a; U01 before update/a; U01 update after-snapshot and later/b.

For every required observation:

```text
expected_sha256 == observed_sha256 == capture.after marker-file sha256
```

File exists, bytes hash to that digest, payload satisfies marker contract. Elapsed
time0…5000ms. Zero duration valid if marker already exists, but must be actual
observation. Missing evidence fails even if a marker appears elsewhere. Recorded
unsuccessful observation remains truthful and fails corresponding acceptance.

Add-only captures MAY optionally observe declared valid server/dual markers,
same naming/path rules; observed digest may be null for absent marker but ALWAYS
equals after-snapshot's actual digest. No marker/wait required just because add
ran. No duplicate observation IDs, undeclared package/path, or detached capture
observation. Invalid-definition and TUI-only packages have no server-marker
obligation. TUI evaluation markers remain absent at every boundary.

## List bytes and builtin fixture

Every successful list ends LF. Tables use LF separators and contain NO CR bytes;
CRLF or missing final LF fails. Existing exact padding/order/message rules stay.
L04 first list exactly `No plugins found`+LF. Second --builtin list has formatted
header and BUILTIN rows only: every data VERSION=-,SOURCE=builtin; opencode.plan
present. No local/package/TUI rows in this empty-external-config fixture.

## Paired tester duties

Structural owner: truthful shared/null scope/schema/proof joins, required marker
observation coverage/naming/digests/snapshot joins. Add negatives for missing
shared proof, omitted resources/false cleanup, missing/duplicate/contradictory
observations and digest disagreements. Semantic owner: marker payload/revision,
add-only absence and strict LF/builtin-only list output, with meaningful negatives.
Ownership paths unchanged. No production introspection/app execution by testers.
Root runs all checks; earlier synthetic passes do not qualify this amendment.

## Analyst v1.3 case-lifetime ownership labels

namespace_id is a CASE-LIFETIMEownershiplabel, notgloballyunique kernelinodeID:

`CASE_ID + ":" + MEASURED_KERNEL_PID_NAMESPACE`

Suffix exactly pid:[DIGITS], e.g. A01:pid:[4026533000]. Complete labels unique
across36cases; kernel suffixes MAYrepeat acrossdifferentcases. Case-owned capture
association, ops/cleanup/Bindings use complete label; sharedscope staysnull. No
newCapturefield is added. Rootexternallybindseachlabel toexactlyoneactualcase
namespace lifetime anddistinctcontroller/initgenerations, measuredpid_namespace
andnetwork_namespace, processmappings/cleanup. Suffix agreeswithmeasuredevidence.
Secondnamespace lifetimewithinonecase isoutsidefixedprofile, cannotreuseitslabel.
Acceptedtransport self.namespace staysrawkernelvalue; only pluginownershiplabel
changes. No schemafields,CLIbehavior,fixtures or36/65countschange.
