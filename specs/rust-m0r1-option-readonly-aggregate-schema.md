# Public aggregate/schema annex — M0.29.b v1.0.5

Analyst-defined public contract; production/helper/private sources are opaque. Historical inputs remain immutable. No test writing until coordinator GO.

```text
Ref={path:absolute,bytes:nonnegative_integer,sha256:lowercase_SHA256}
OpaqueRef=Ref+{opaque:true,root_verified:boolean}
Aggregate={schema_version:1,task:"M0.29.b",contract_version:"1.0.5",baseline_commit:PIN,
 inputs:{plan:Ref,execution_mask:Ref,obligations:Ref,literal_slices:Ref,oracles:Ref,coverage:Ref,reuse_bindings:Ref[],additional_accepted_uses:Ref[]},
 owners:{MO:Ref,RE:Ref,SL:Ref,AU:Ref,ST:Ref},compatibility:Compatibility[],rows:RowResolution[105],
 capture_status:"complete"|"incomplete",parameter_verdicts:ParameterVerdict[23],parent_status:"partial",independent_audit:Ref,archive_index:Ref,private_sources:OpaqueRef[]}
Compatibility={artifact:Ref,recorded_contract_version:string,applies_amendments:string[],scope_note:string}
RowResolution={id:string,disposition:"execute"|"accepted_reuse",owner:"MO"|"RE"|"SL"|"AU"|"ST",prospective_recipe_pointer:string,observation:{artifact:Ref,pointer:string},original_scope:string,new_u_execution_claimed:boolean}
```

Execute resolves exactly one complete capture in its owner report; reuse preserves original qualified argv/env/cwd, including unknown metadata, and claims no new-U execution. Complete capture requires96selected executions plus supporting/cleanup proof; it does not imply accepted parameters. Original fixture/corpus scope remains23records/76variants/105rows/9reuses. Setup failures remain retained/excluded.

```text
LiteralSlice={owner:string,source_slice:OpaqueRef,case_ids:string[],cases:[{id,complete_argv:string[],cwd:string,environment_descriptor:object,fixture_refs:Ref[],expected_selection:"U"|"V"|"private"|"none"|"capture_characterization",phase:"base"|"default_limit_probe"}]}
Coverage={source_obligations:Ref,records:CoverageRecord[23]}
CoverageRecord={id:string,declaration:object,variants:[{obligation_id:string,variant_index:integer,literal_variant:string,atoms:Atom[]}]}
Atom={id:string,purpose:string,status:"covered"|"uncovered",evidence:[{planned_case_id:string|null,observation:{artifact:Ref,pointer:string},disposition:"execute"|"accepted_reuse"|"additional_accepted_use",assertion_ids:string[],scope_note:string}],missing_reason:string|null}
```

Secrets use length/SHA descriptors. Safe public fixtures retain literal values/IDs and independent expectations. Private slice/trace/helper files are never opened by tester. `capture_characterization` requires explicit actual Source outcome and functional limitation; it is not unrestricted selection permission. All76variant texts/indices and declarations, including cardinality:null, stay unchanged; splitting atoms cannot remove original obligations.

| Obligation family | Exact required evidence |
| --- | --- |
| Each owner standalone omitted/default | C01 plus exact baseline/purpose proof |
| Standalone true/false/negation | C02/C03/C04 spellings and independent selection |
| Server valid/empty/missing | C03 or exact explicit-U use; C05/C06 |
| Placement/conflict | C08/C07 |
| Refused/auth-rejected | qualified same-owner refusal; all5CON-*-401 |
| Format choices/invalid | AU-F-*,SL-F-*; separate exact omitted-default proof |
| Six stats boolean spellings | ST-B-FLAG-T/F/N; omitted defaults separately |
| Numeric0/1/inline−1/noninteger/repeat | *-N-PARAM-* exact family |
| Numeric empty/missing | *-E-PARAM-* |
| Alias | actual frozen case-plan ID SL-A-n; never invent alias ID |
| Project empty/missing | ST-P-empty/missing |
| Project dot/ID | exact accepted stats uses, purpose-limited |
| Range conflicts | ST-R-days-year/days-all/year-all |
| Default limit5 | ST-LIMIT-DEFAULT-PROBE,7models/6tools fixture |

Positive year/defaultmaxcount100 and other qualified atoms may use additional accepted-use proofs without additional planned/executed rows.

```text
Oracles={schema_version:1,task:"M0.29.b",contract_version:"1.0.5",cases:{CASE_ID:{exit:integer,stdout:{text:string,bytes:integer,sha256:string},stderr:{private_bytes:integer,private_sha256:string,public_diagnostic:string},assertions:[{id:string,kind:string,expected:JSON_value,expected_source:Ref|string}],characterization:object|null,functional_limitation:object|null}},independently_expected_data:Ref[],preservation_rules:object,permitted_discovery:object[]}
```

Exact stream hashes characterize observed bytes. Semantic expectations derive from public fixture arithmetic/protocol/declarations or explicitly retained Source characterization. Captured HTTP/result bytes cannot silently become an independent golden. Validator interface is `validate_model(bundle:dict)->None`; error format is `CASE_OR_OBLIGATION_ID:GUARD_ID`, consistently normalized, no raw operands. Positive and coherent semantic negatives share this validator; repair unrelated mirrors/bindings and assert intended guard.

Stable guards:

```text
OPTB01.INPUT_REF OPTB01.PLAN_MASK OPTB01.DECLARATION OPTB01.VARIANT_MAP OPTB01.REUSE_SCOPE
OPTB02.ARGV_ENV OPTB02.SELECTION OPTB02.CONNECTION_STATUS
OPTB03.VALUE OPTB03.DOMAIN OPTB03.CARDINALITY OPTB03.ALIAS OPTB03.FORMAT
OPTB04.STATS_ARITHMETIC OPTB04.DEFAULT_LIMIT OPTB04.SESSION_RESULT OPTB04.AUTH_RESULT OPTB04.PRESERVATION OPTB04.PHASE_ORDER
OPTB05.STREAM OPTB05.CLOCK OPTB05.LIFECYCLE OPTB05.AUDIT OPTB05.ARCHIVE OPTB05.PRIVACY
OPTB06.ACCEPTANCE
```

Final Bindings references Aggregate and every public input/owner/audit/archiveindex. Avoid circular hashes: owner audits keep existing payload bindings; aggregate audit binds canonical row/coverage/owner-Ref summary before Aggregate/Bindings finalization. Audit requires host generations, launch instances, private-child/endpoint ownership, physical nonrunning/path absence and declared sampling limitations. Exact child wait status may be unknown only where bounded independent cleanup is the declared proof.

ParameterVerdict acceptance requires every atom of every original variant covered and all linked assertions/audit checks passing. Otherwise retain partial and exact uncovered atoms. Both parent profiles/remaining batches remain partial. Original1.0.3mask/captures and1.0.4AUartifact versions require explicit compatibility entries; do not relabel immutable history or treat historical runtime_ready:false as invalidating later captures.
