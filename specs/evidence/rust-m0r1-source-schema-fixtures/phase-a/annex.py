"""Produce reviewable reference specifications, not materialized fixtures/tests."""
from pathlib import Path
import json
ROOT=Path('specs/evidence/rust-m0r1-source-schema-fixtures/phase-a')
def read(name):return json.loads((ROOT/name).read_text())
def write(name,data):(ROOT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
index=read('state-index.json');snapshots=read('structural-snapshots-draft.json');sources=read('source-index.json')['sources'];operations=read('revision-operations.json')
history=read('representation-history-ranges-draft.json')

def cite(lineage,path,start=None,end=None):
    s=next(x for x in sources if x['lineage']==lineage and x['path']==path)
    return {'commit':s['commit'],'path':path,'sha256':s['sha256'],'git_blob':s['git_blob'],'lines':[start,end] if start else [1,s['lines']],'capture':s['capture']}
M='packages/core/src/database/migration/'
V='packages/core/src/database/v1-migration.bun.ts'
J='packages/core/src/database/migration.ts'
representations=[
 {'id':'json-v1-message-part','table':'message,part','column':'data','discriminator':'message.role / part.type','fields':'Exact SessionV1.User, Assistant and Part union fields in pinned declaration; row IDs override embedded id/sessionID/messageID during boundary decoding.',
  'ordering':'decoded messages sort by time_created then JS localeCompare(id); decoded parts sort by JS localeCompare(id), group by message_id; projected output gets contiguous seq starting 0.',
  'evidence':[cite('current','packages/schema/src/v1/session.ts'),cite('current',V,224,491)],'scope':'V1 source records; not equivalent to V2 projected JSON'},
 {'id':'json-v2-projected','table':'session_message','column':'data','discriminator':'table.type; JSON omits id/type','fields':'Pinned SessionMessage.Info encoded union excluding id and type. time.created required by Base; per-type fields use exact declaration capture. This is final-pin contract, not proof every prefix already uses it.',
  'ordering':'seq scoped to session_id; unique after 20260604172448; next import reads ORDER BY seq; V1 transform assigns contiguous seq.',
  'evidence':[cite('current','packages/core/src/session/sql.ts',21,119),cite('current','packages/schema/src/session-message.ts'),cite('current',V,887,905)],'scope':'baseline target and next import projected rows'},
 {'id':'session-json-columns','table':'session/session_v2','column':'model,metadata,summary_diffs,revert,permission,fork_boundary','discriminator':'column-specific schema','fields':{'model':['id','providerID','variant?'],'metadata':'Session.Metadata','summary_diffs':'FileDiff.LegacyInfo[]','revert':'Session.Revert | RevertV1','permission':'Permission.Ruleset','fork_boundary':'Session.ForkBoundary'},
  'ordering':'none for object fields; array order retained','evidence':[cite('current','packages/core/src/session/sql.ts',29,83)],'scope':'only columns present in each snapshot; historical prefix shapes need revision-specific qualification'},
 {'id':'project-paths','table':'project','column':'worktree,sandboxes,commands','discriminator':'column','fields':{'worktree':'absolute path text','sandboxes':'JSON array of absolute-path strings','commands':'JSON object with optional start string'},'ordering':'sandboxes array order retained','evidence':[cite('current','packages/core/src/project/sql.ts',13,33),cite('current','packages/core/src/database/path.ts')],
  'scope':'baseline read/write paths; Windows readback maps slash drive/UNC paths to platform separators'},
 {'id':'instruction-json','table':'instruction_blob,instruction_entry,instruction_state','column':'value,initial_values,current_values','discriminator':'column','fields':'value is Schema.Json or SQL NULL; removed is integer-encoded boolean; state initial/current values are Instruction.Values (exact pinned declaration).','ordering':'entry composite PK(session_id,key); through_seq and epoch_start explicit','evidence':[cite('current','packages/core/src/session/sql.ts',172,218),cite('current','packages/schema/src/instruction.ts')],'scope':'baseline target; historical rewrites retained separately'},
 {'id':'pending-and-inbox','table':'session_pending,session_inbox','column':'data,payload','discriminator':'table.type','fields':'pending: UserPayload | SyntheticPayload | empty record; inbox: UserPayload | SyntheticPayload | CompactionPayload | MovePayload; exact pinned schema capture.','ordering':'pending admitted_seq / inbox enqueued_seq scoped to session_id, delivery explicit','evidence':[cite('current','packages/core/src/session/sql.ts',120,171),cite('current','packages/schema/src/session-inbox.ts')],'scope':'only tables/columns present in snapshot'},
 {'id':'migration-progress','table':'kv','column':'value','discriminator':'phase','fields':{'key':'migration.v1-v2','variants':[None,{'phase':'sessions'},{'phase':'sessions','cursor':'ses_sf_v1'},{'phase':'completed'}]},'ordering':'legacy session traversal descending id; durable cursor resumes strictly id < cursor','evidence':[cite('current',V,96,101),cite('current',V,493,695)],'scope':'data variants, not separate physical schema versions'}]
transforms=[
 {'revision':'20260410174513_workspace-name','lineage':'current,historical','guards':['workspace columns contain name -> SELECT existing name; otherwise SELECT empty string'], 'effect':'rebuild workspace with name TEXT DEFAULT empty-string NOT NULL; other listed fields copied; drop old then rename; FK pragmas bracket source SQL','evidence':cite('current',M+'20260410174513_workspace-name.ts',8,29)},
 {'revision':'20260511173437_session-metadata','lineage':'current,historical','guards':['session.metadata already present -> return; otherwise ADD metadata text'], 'aliases':['20260530232709_lovely_romulus'],'effect':'same column previously shipped under alias; named alias remains journal identity, not new baseline revision; unnamed alias timestamp has no baseline match','evidence':cite('current',M+'20260511173437_session-metadata.ts',8,13)},
 {'revision':'20260601010001_normalize_storage_paths','lineage':'current,historical','guards':['drive-letter-backslash or UNC worktree/directory; sandboxes/path normalization conditional on Windows-associated normalized parent'], 'effect':'four exact UPDATE predicates/replacements retained in revision-operations; POSIX paths containing backslashes are not globally rewritten','evidence':cite('current',M+'20260601010001_normalize_storage_paths.ts',8,19)},
 {'revision':'20260603040000_session_message_projection_order','lineage':'current,historical','guards':[], 'effect':'DELETE all projected messages before adding NOT NULL seq; order cannot be inferred truthfully from prelaunch projections; does not promise projection preservation','evidence':cite('current',M+'20260603040000_session_message_projection_order.ts',8,17)},
 {'revision':'20260622170816_reset_v2_session_state','lineage':'current,historical','guards':[], 'effect':'DELETE session_context_epoch, session_input, session_message, event, event_sequence; no schema equivalence implies data preservation','evidence':cite('current',M+'20260622170816_reset_v2_session_state.ts',8,12)},
 {'revision':'20260707120000_migrate_prelaunch_v2_state','lineage':'historical','guards':['queued compaction messages are deleted','message types skill/shell/assistant/compaction/synthetic decode synchronously; invalid JSON can fail','events ordered aggregate_id,seq track compaction reason per aggregate'],
  'effect':{'skill':'retain metadata,time,skill(data.skill ?? id ?? name),name,text','shell':'flatten shellID/command/status/exit from top-level ?? nested shell; keep output','assistant':'project allowed fields and normalize content/tool state','tool_state':'pending/streaming -> streaming input; running retains input,structured,content; completed adds result; error adds error/result','compaction':'failed gets generic error fallback; nonfailed retains status,reason,summary,recent; queued dropped','synthetic':'metadata,time,text,description only','events':'skill version normalized to .1; compaction started recent default empty; failed reason data ?? tracked ?? manual and generic error fallback; ended clears tracked reason without rewrite; compaction.delta.1 deleted; revert files file ?? path'},
  'exact_functions':'messageData,assistantContent,toolState,eventData,object,defined retained verbatim in capture; undefined properties omitted','evidence':cite('historical',M+'20260707120000_migrate_prelaunch_v2_state.ts')},
 {'revision':'20260722170000_canonical_tool_results','lineage':'historical','guards':['assistant only; keyset id ascending batches 1000','undecodable JSON skipped with warning','content array tool parts with object state and running/completed/error plus structured or result only'],
  'effect':{'running':'state status,input object,metadata object(structured)','completed':'preserve nonempty content else text of pretty JSON(nonempty structured or unwrapped result); metadata nonempty JSON structured else JSON metadata','error':'status,input,error; preserve nonempty content only; metadata selection same','hosted':'executed=true and result object with value -> providerResultState merge result:value','durable_events':'intentionally unchanged'},'evidence':cite('historical',M+'20260722170000_canonical_tool_results.ts')},
 {'revision':'20260804233008_loose_psylocke','lineage':'current,bridge','guards':['completed marker 20260730195856_optional_session_title -> bridge branch','bridge: any legacy message whose session has no projected message -> fail Previous V2 database contains V1-only session history'],
  'effect':{'bridge':'rename session -> session_v2; replace four session indexes; drop data_migration, session_context_epoch, session_input IF EXISTS; return','ordinary':'create canonical V2 tables IF NOT EXISTS; ADD event.created DEFAULT 0 NOT NULL; replace session_message without row copy; drop data_migration/session_context_epoch/session_input unconditionally'},'evidence':cite('current',M+'20260804233008_loose_psylocke.ts')},
 {'revision':'20260805200742_import_legacy_credentials','lineage':'current,bridge','guards':['missing/unreadable auth.json -> return','decoded JSON must be object excluding null/array or fail Legacy credential file must contain an object','invalid entry/empty trimmed integration ID skipped; existing credential integration ID skipped'],
  'effect':'api -> key and optional metadata; wellknown token -> key plus ordered deduplicated wellknown:sources; oauth metadata accountId -> accountID and enterpriseUrl; method openai=chatgpt-browser, github-copilot/opencode/xai=device, else oauth. IDs and times generated at execution, not fixed source constants.','evidence':cite('current',M+'20260805200742_import_legacy_credentials.ts')},
 {'revision':'legacySessionV1','lineage':'V1','guards':['boundary decode invalid-message/invalid-part/orphan-part -> warning/skip','compaction requires completed successful paired assistant summary; otherwise omit','subtask-only user and matching task assistant omitted'],
  'effect':'V1 user visible ordinary text + unavailable file notices; synthetic text separated; files/agents become attachments. Assistant content text/reasoning/tool migrated; snapshot/finish/error/tokens normalized; per-session usage sums all decoded assistants; latest eligible user supplies missing agent/model; revert/time_compacting cleared. Full function and tool/error/file helpers retained in pinned capture.','evidence':cite('current',V,224,491)}]
write('representation-catalog-draft.json',{'evidence_kind':'K','runtime_established':False,'representations':representations,'transforms':transforms,'warning':'Final-pin declaration is not retroactively an exact JSON contract for every earlier prefix. Remaining prefix field/discriminator questions are explicit in inventory.'})

journals=[
 {'id':'modern','ddl':'CREATE TABLE migration (id TEXT PRIMARY KEY, time_completed INTEGER NOT NULL)','record':'each ordered_revision_id has its own completed row; fixed specification time_completed=1700000000000','rule':'skip exact completed IDs; unknown named IDs do not globally reject; holes run missing input revisions in input order','evidence':cite('current',J,61,163)},
 {'id':'drizzle-named','ddl':'CREATE TABLE __drizzle_migrations (id INTEGER PRIMARY KEY, hash text NOT NULL, created_at numeric, name text, applied_at TEXT)','rule':'only when modern journal empty: copy non-null name, INSERT OR IGNORE; timestamp not used when name column exists; named unknown/holey sets not universally rejected','evidence':[cite('current',J,70,88),cite('current','packages/core/test/database-migration.test.ts',590,607)]},
 {'id':'drizzle-unnamed','ddl':'CREATE TABLE __drizzle_migrations (id integer PRIMARY KEY, hash text, created_at integer)','rule':'only when modern journal empty and name column absent: UTC strftime timestamp prefix must match a current input migration; unknown unnamed timestamp fails. null created_at ignored. Fixed timestamps derive UTC revision prefix, not arbitrary semantic version.','evidence':[cite('current',J,89,111),cite('current','packages/core/test/database-migration.test.ts',97,126)]}]

# These rows are a construction specification only, never executed or encoded as
# a SQLite fixture. Complete per-schema columns allow independent fixture writers
# to instantiate fresh DDL then insert records without replay over seeded data.
def row(table,values):
    return {c['name']:values.get(c['name'],0 if c['not_null'] and c['type'].lower() in ['integer','real'] else None) for c in table['columns']}
project={'id':'sf-project','worktree':'/synthetic/source-schema','vcs':'git','name':"Source's synthetic project",'icon_url':'https://example.invalid/icon.png','time_created':100,'time_updated':200,'time_active':200,'sandboxes':'[]','commands':'{"start":"echo synthetic"}'}
session={'project_id':'sf-project','slug':'source-schema','directory':'/synthetic/source-schema','title':"Synthetic session's title",'version':'1','time_created':110,'time_updated':210,'agent':None,'model':None}
v1_data={'role':'user','time':{'created':120},'agent':'build','model':{'providerID':'synthetic-provider','modelID':'synthetic-model'}}
projected_data={'text':"Synthetic user's message",'time':{'created':120}}
fixtures=[]
for s in snapshots:
    names={t['name']:t for t in s['tables']};rows=[]
    created=any(c['name']=='created' for c in names.get('event',{}).get('columns',[]))
    bad_july=s['lineage']=='historical' and created and s['revision']!='20260730195856_optional_session_title'
    historical_marker=s['lineage']=='historical' and s['revision']=='20260730195856_optional_session_title'
    bridge_reject=s['lineage']=='bridge' and 'message' in names and 'session_message' in names and 'session' in names
    rows.append({'table':'project','record':row(names['project'],project)})
    next_profile=s['lineage']=='next'
    v1_conversion_applicable='message' in names and 'session' in names and s['lineage'] not in ['bridge','next'] and not historical_marker
    canonical='session_v2' if 'session_v2' in names else 'session'
    canonical_id='ses_sf_v2' if canonical=='session_v2' or s['lineage'] in ['bridge','next'] else 'ses_sf_v1'
    rows.append({'table':canonical,'record':row(names[canonical],{**session,'id':canonical_id,'version':'2' if 'session_message' in names else '1'})})
    if 'session' in names and canonical!='session':rows.append({'table':'session','record':row(names['session'],{**session,'id':'ses_sf_v1'})})
    if 'message' in names:
        legacy_id='ses_sf_v1' if canonical=='session_v2' and 'session' in names else canonical_id
        rows.append({'table':'message','record':row(names['message'],{'id':'msg_sf_v1','session_id':legacy_id,'time_created':120,'time_updated':121,'data':json.dumps(v1_data,separators=(',',':'))})})
        rows.append({'table':'part','record':row(names['part'],{'id':'prt_sf_text','message_id':'msg_sf_v1','session_id':legacy_id,'time_created':120,'time_updated':121,'data':json.dumps({'type':'text','text':projected_data['text']},separators=(',',':'))})})
    if 'session_message' in names:
        for msgid,seq,created,body in [('msg_sf_later',4,125,'Later synthetic message'),('msg_sf_projected',1,120,projected_data['text'])]:
            rows.append({'table':'session_message','record':row(names['session_message'],{'id':msgid,'session_id':canonical_id,'type':'user','seq':seq,'time_created':created,'time_updated':created+1,'data':json.dumps({'text':body,'time':{'created':created}},separators=(',',':'))})})
    if 'event_sequence' in names:
        rows.append({'table':'event_sequence','record':row(names['event_sequence'],{'aggregate_id':canonical_id,'seq':4,'owner_id':None})})
    has_projected_seq='session_message' in names and any(column['name']=='seq' for column in names['session_message']['columns'])
    projected_source_rows=[item['record'] for item in rows if item['table']=='session_message']
    projected_source_rows=sorted(projected_source_rows,key=(lambda item:(item['seq'],item['id'])) if has_projected_seq else (lambda item:(item['time_created'],item['id'])))
    projected_order_by='seq' if has_projected_seq else 'time_created,id' if 'session_message' in names else 'not-applicable'
    projected_output_rows=[]
    for source_row in projected_source_rows:
        projected_output={'id':source_row['id'],'type':source_row['type'],'data':json.loads(source_row['data'])}
        if 'seq' in source_row:projected_output['seq']=source_row['seq']
        projected_output_rows.append(projected_output)
    specid='fixture-spec:'+s['schema_id']
    fixtures.append({'fixture_spec_id':specid,'schema_id':s['schema_id'],'materialized':False,'construction':['Create isolated empty database/file in a future authorized fixture phase.','Construct exact endpoint DDL from reviewed snapshot, including journal envelope selected explicitly. Never replay historical migrations over these nonempty records.','Insert project, session(s), legacy message/part, projected messages and aggregate watermark in listed dependency order.','Use only fixed synthetic values below; no user database or credentials.'],
        'records':rows,'journal_ids':s['ordered_revision_ids'] if not next_profile else [],'journal_time_completed':1700000000000,
        'expected_structural_readback':{'records':'exact table/record values above including nulls, apostrophes and raw JSON text','relationships':['session.project_id -> sf-project','part.message_id -> msg_sf_v1 when present','all projected messages reference canonical session'],'projected_message_order':[item['id'] for item in projected_source_rows],'projected_message_order_by':projected_order_by,'application_readback':'unestablished; requires isolated baseline public readback after admission; structural SQL alone is insufficient'},
        'variants':['modern journal','named Drizzle envelope where applicable','unnamed matching timestamps where applicable']+(['migration.v1-v2 absent/sessions/sessions+cursor/completed where kv exists'] if 'kv' in names else []),
        'exclusions':'Broader r02/r03 populations; actual fixture files and DB execution; no preservation claim for reset/deleted projections.'})
    fixtures[-1]['expected_application_mapping_K'] = {
        'next_import': {'operation': 'V1Migration.run({ nextDatabasePath: isolated_source_path })', 'destination_preconditions': ['baseline target schema initialized', 'session legacy table exists (may be empty)', 'migration.v1-v2 is absent or phase sessions, never completed'], 'project': {'id':'sf-project','time_active':200,'icon_url_override':'https://example.invalid/icon.png' if s['revision']=='minimal' else None,'icon_color':None,'commands':None if s['revision']=='minimal' else project['commands']}, 'session': {'id':canonical_id,'project_id':'sf-project','fork_boundary':None,'time_suspended':None}, 'messages': {'ids_in_seq_order':['msg_sf_projected','msg_sf_later'],'seq':[1,4],'raw_data':'copied unchanged, including apostrophe'}, 'event_sequence':{'aggregate_id':canonical_id,'seq':4,'owner_id':None}, 'progress':{'phase':'completed'}} if next_profile else None,
        'simple_V1_conversion': {'operation':'V1Migration.run after baseline schema admission', 'conditions':['legacy session table and row exist', 'progress absent or sessions and cursor permits selected row', 'fixture has one ordinary user and text part, no assistant/tool/compaction'], 'session_id':'ses_sf_v1' if canonical=='session_v2' and 'session' in names else canonical_id, 'message':{'id':'msg_sf_v1','type':'user','seq':0,'data':projected_data}, 'watermark':0, 'derived_session':{'agent':'build','model':{'id':'synthetic-model','providerID':'synthetic-provider','variant':'default'},'cost':0,'tokens_input':0,'tokens_output':0,'tokens_reasoning':0,'tokens_cache_read':0,'tokens_cache_write':0,'revert':None,'time_compacting':None}, 'progress':{'phase':'completed'}} if v1_conversion_applicable else None,
        'qualification':'Expected from pinned source only. Not an observed migration/readback result. Ordinary migrations may erase projection records before V1 conversion; bridge fixtures with a seeded V1-only session are rejected by the marker guard before rename, while a completed bridge without that condition bypasses ordinary V1 conversion.'}
    mapping=fixtures[-1]['expected_application_mapping_K']
    if next_profile:
        mapping['next_import']['messages']={'ordered_rows':projected_output_rows,'ordering':projected_order_by,'raw_data':'copied unchanged'}
        mapping['next_import']['source_database']='XDG_DATA_HOME/opencode/opencode-next.db (read-only source)'
        mapping['next_import']['destination_database']='XDG_DATA_HOME/opencode/opencode-local.db (initialized baseline target)'
        mapping['next_import']['destination_preconditions']=['baseline migration ledger is complete','legacy session table exists and may be empty','kv migration.v1-v2 is {"phase":"sessions"}, not completed','both owned database files exist before service startup']
        mapping['next_import']['startup_order']=['create exact next source file','create exact initialized local destination and unfinished progress row','start owned baseline CLI service','wait for public V1 migration status completed','perform fixture-specific exports']
        mapping['next_import']['completion_status_route']='/api/experimental/migration/v1'
    if s['lineage']=='bridge':
        mapping['completed_marker_bridge']={'source_endpoint':'session_v2 exists; legacy session table absent','marker_effect':'The completed historical marker bridge renames session to session_v2, replaces four session indexes, drops data_migration/session_context_epoch/session_input if present, preserves session_message rows, and returns before ordinary projection/event resets.','v1_migration_effect':'V1Migration.run returns completed before import because sqlite_master has no legacy session table.','session_ids':[item['record']['id'] for item in rows if item['table'] in ['session','session_v2']],'projected_rows':projected_output_rows,'projected_order_by':projected_order_by,'application_scope':'Source-derived expectation only; no startup/readback was run.'}
    if historical_marker:
        mapping['simple_V1_conversion']=None
        mapping['completed_historical_marker']={'source_endpoint_table':'session','source_session_id':canonical_id,'renamed_target_table':'session_v2','renamed_target_session_id':canonical_id,'marker_effect':'The completed historical marker renames session to session_v2, preserves the existing session_message rows, and returns before ordinary projection/event resets.','v1_migration_effect':'V1Migration.run returns completed because the legacy session table is absent after rename; no V1 conversion is expected.','projected_session_id':canonical_id,'projected_rows':projected_output_rows,'projected_order_by':projected_order_by,'application_scope':'Source-derived expectation only; no startup/readback was run.'}
        mapping['qualification']='Completed historical marker route preserves the fixed projected user rows under ses_sf_v1 after renaming the Session table to session_v2; V1Migration returns before conversion. This is a pinned source expectation, not observed readback.'
    if 'session_message' in names:
        mapping['projected_source_rows']={'rows':projected_output_rows,'ordering':projected_order_by,'sequence_field_present':has_projected_seq}
    fixture=fixtures[-1]
    fixture['seeded_payload_contract_K']={
        'project':{'sandboxes':{'exact_json':'[]','decoded':[],'applicable':'when the endpoint declares project.sandboxes'},'commands':{'exact_json':'{"start":"echo synthetic"}','decoded':{'start':'echo synthetic'},'applicable':'when the endpoint declares project.commands; no row field when the endpoint omits that column'}},
        'v1_user_text':{'message_id':'msg_sf_v1','message_data':v1_data,'part_id':'prt_sf_text','part_message_id':'msg_sf_v1','part_data':{'type':'text','text':projected_data['text']},'created':120,'updated':121,'no_assistant_or_unseeded_union_variants':True},
        'projected_user_text':{'rows':projected_output_rows,'ordering':projected_order_by,'data_omits_row_id_and_type':True,'applicable':'when session_message is declared'},
        'session_json':{'value':None,'meaning':'SQL NULL in nullable session JSON columns; no populated object contract is asserted'},
        'not_seeded':['metadata','attachments','references','skills','assistant messages','tool messages']}
    fixture['source_application_outcomes_K']={
        'v1_conversion':{'applicable':v1_conversion_applicable,'session_id':'ses_sf_v1' if v1_conversion_applicable else None,'message':{'id':'msg_sf_v1','type':'user','seq':0,'data':{'text':projected_data['text'],'time':{'created':120}}} if v1_conversion_applicable else None,'watermark':0 if v1_conversion_applicable else None,'derived_model':{'id':'synthetic-model','providerID':'synthetic-provider','variant':'default'} if v1_conversion_applicable else None,'derived_agent':'build' if v1_conversion_applicable else None,'usage':{'cost':0,'tokens_input':0,'tokens_output':0,'tokens_reasoning':0,'tokens_cache_read':0,'tokens_cache_write':0} if v1_conversion_applicable else None,'revert':None if v1_conversion_applicable else None,'time_compacting':None if v1_conversion_applicable else None,'evidence_scope':'Pinned conversion control flow; not an observed admission or public readback.'},
        'projected_messages':{'applicable':'session_message' in names,'expected_source_rows':[{'id':'msg_sf_projected','type':'user','seq':1,'data':projected_data},{'id':'msg_sf_later','type':'user','seq':4,'data':{'text':'Later synthetic message','time':{'created':125}}}],'ordering':'seq','qualification':'Expected source rows only; actual post-admission preservation follows exact pending reset/drop operations.'},
        'next_import_applicable':next_profile,
        'bridge_marker_route':{'source_endpoint':'completed marker bridge produced the session_v2 endpoint; the fixture journal marks its ordered prefix complete, so baseline startup does not replay that historical branch','marker_effect':'rename session to session_v2; replace four session indexes; drop data_migration, session_context_epoch, and session_input if present; return before ordinary projection/event resets','legacy_session_table_present':'session' in names,'conditional_rejection':{'condition':'a seeded legacy message belongs to a Session with no projected session_message row','error':'Previous V2 database contains V1-only session history','success_export_assertion':False} if 'message' in names and 'session_message' in names and 'session' in names else None} if s['lineage']=='bridge' else None,
        'completed_historical_marker':{'source_session_id':canonical_id,'renamed_target_table':'session_v2','projected_session_id':canonical_id,'projected_rows':projected_output_rows,'projected_order_by':projected_order_by,'v1_conversion':'not applicable; run returns completed after the legacy session table is absent'} if historical_marker else None,
        'conditional_rejection':{'condition':'the seeded legacy message belongs to ses_sf_v1, which has no projected session_message row','error':'Previous V2 database contains V1-only session history','success_export_assertion':False} if bridge_reject else {'condition':'exact historical endpoint already has event.created and the ordinary loose migration branch attempts to add it again','error':'SQLite duplicate-column migration failure; exact diagnostic wording is unestablished','success_export_assertion':False} if bad_july else None,
        'conditional_reset_note':'Any pending reset/delete listed in preservation.reset_or_dropped takes precedence over source-row retention.'}
    fixture['source_application_outcomes_K']['projected_messages']={'applicable':'session_message' in names,'expected_source_rows':projected_output_rows,'ordering':projected_order_by,'sequence_field_present':has_projected_seq,'qualification':'Source row shape and order only; post-admission projection/reset outcome is separately listed below.'}
    fixture['public_operations_K']={
        'isolated_startup':'Use the isolated roots and authenticated readiness operation in public-operations-draft.json; source schema is freshly constructed before rows are inserted.',
        'source_session_ids':[record['record']['id'] for record in rows if record['table'] in ['session','session_v2']],
        'expected_route':'conditional-rejection' if bridge_reject or bad_july else 'public-export',
        'readback':'When expected_route is conditional-rejection, require the fixture\'s exact logical condition and make no success-export assertion; otherwise compare canonical HTTP export then explicit-ID CLI export to this fixture\'s source_application_outcomes_K and expected_application_mapping_K. Compare list membership to this fixture\'s own source IDs only.',
        'absent_session_probe':{'id':'ses_sf_absent','http_status':404,'must_not_create':True},
        'cleanup':'Stop only the owned local service, prove its listener/process is gone, and retain actual exit/reap outcome.',
        'no_file_payload':True}
    s['fixture_spec_id']=specid
    s['journal_envelopes']=[j['id'] for j in journals] if not next_profile else []
    s['representations']=[r['id'] for r in representations if any(t in names for t in r['table'].replace('/',',').split(','))]
    s['data_variants']=['auth.json absent; no ambient credential import']
    if 'kv' in names:s['data_variants'].append('migration.v1-v2 absent | sessions without cursor | sessions cursor | completed')
    s['admission']={'classification':'known-rejected' if bad_july or bridge_reject else 'supported-declared','conditions':
        ['exact historical prefix with event.created already present; no completed final marker and no loose_psylocke completion: baseline ordinary loose branch attempts duplicate ADD event.created'] if bad_july else
        ['completed marker guard rejects this fixed fixture because its V1 message belongs to ses_sf_v1 without a projected session_message row'] if bridge_reject else
        ['next source must contain project,session,session_message; required columns present; nullable fallback rules apply; use V1Migration.run nextDatabasePath and destination legacy-table precondition'] if next_profile else
        ['exact coherent endpoint and complete named prefix journal; auth.json absent; baseline apply path sees session/session_v2; other/holey journals evaluated individually']+(['bridge must contain marker and no V1-only message session without any projected messages'] if s['lineage']=='bridge' or s['revision']=='20260730195856_optional_session_title' else []),
        'evidence':[cite('current',J),cite('current',M+'20260804233008_loose_psylocke.ts')],'runtime_established':False}
    pending=[o for o in operations if o['lineage']=='current' and o['revision'] not in s['ordered_revision_ids']]
    if bad_july or bridge_reject:
        marker_order=next(i for i,o in enumerate(operations) if o['lineage']=='current' and o['revision']=='20260804233008_loose_psylocke')
        effective_pending=[o for o in pending if operations.index(o)<marker_order]
    elif historical_marker:
        effective_pending=[o for o in pending if o['revision']!='20260804233008_loose_psylocke']
    else:
        effective_pending=pending
    destructive=[{'revision':o['revision'],'sql':p['sql'],'line':p['line']} for o in effective_pending for p in o['operations'] if p['sql'].startswith(('DELETE','DROP TABLE','UPDATE'))]
    s['preservation']={'classification':'unestablished','retained':'Source mappings specify retained fields; positive actual application preservation is not observed in phase A.','reset_or_dropped':destructive,'evidence':'revision-operations.json + representation-catalog-draft.json','conditions':'apply exact pending source branch; bridge early return excludes ordinary branch replacement; V1 progress controls conversion independently of physical schema'}
    fixtures[-1]['source_application_outcomes_K']['pending_reset_or_drop_operations']=destructive
    s['unresolved_facts']=['N: actual baseline admission/migration/application readback for this exact fixture and journal envelope has not run.',
        'K: independent review must verify exact seeded-field/range references and the fixture-specific route; unseeded union variants have no compatibility claim.',
        'K: verify SQLite table rename foreign-key/index metadata semantics against pinned SQLite version; normalized FK targets here are static model intent, not sqlite_master observation.']
write('journal-envelopes-draft.json',{'envelopes':journals,'alias_cases':[{'alias':'20260530232709_lovely_romulus','canonical_column_revision':'20260511173437_session-metadata','named':'metadata presence guard prevents duplicate column; no synthetic canonical journal alias asserted','unnamed':'not in current input timestamp prefixes, so unnamed timestamp is rejected if encountered during seeding'}], 'negative_conditions':[
 {'condition':'nonempty nonunderscore table namespace without session or session_v2','error':'Database is not empty and has no session table'},
 {'condition':'empty modern journal + unnamed Drizzle nonnull timestamp with no matching baseline revision prefix','error':'Legacy migration timestamp <created_at> does not match any known migration'},
 {'condition':'completed previous V2 marker + any message session without projected session_message row','error':'Previous V2 database contains V1-only session history'},
 {'condition':'unmarked historical endpoint with existing event.created and loose migration not completed','error':'duplicate ADD event.created in ordinary loose branch (SQLite diagnostic wording unestablished)'}]})
write('fixture-specifications-draft.json',fixtures)
matrix=read('representation-state-matrix-draft.json')
anchors=read('representation-anchor-sources-draft.json')
fixture_by_id={fixture['schema_id']:fixture for fixture in fixtures}
preprojection={'current':[],'historical':[]}
for state in matrix['states']:
    fixture=fixture_by_id[state['schema_id']]
    declared_tables={record['table'] for record in fixture['records']}
    seeded_fields={(value['table'],value['column']) for value in state['seeded_encoded_values']}
    range_lineage='historical' if state['lineage']=='historical' else 'current'
    range_groups=history['ranges'][range_lineage]['ranges']
    v1_range=range_groups['v1_user_textpart_schema']
    writer_range=range_groups['writer_encoder_reader']
    projection_range=history['prefix_to_target'][range_lineage+'_to_target']['ranges']['writer_projection']
    state['seed_field_coverage']={
        'project.sandboxes':'exact seeded JSON []' if ('project','sandboxes') in seeded_fields else 'not applicable: absent from fixed row or endpoint',
        'project.commands':'exact seeded JSON {"start":"echo synthetic"}' if ('project','commands') in seeded_fields else 'not applicable: absent from fixed row or endpoint',
        'message.data':'exact seeded ordinary V1 user payload' if ('message','data') in seeded_fields else 'not applicable: V1 message table absent',
        'part.data':'exact seeded text part payload' if ('part','data') in seeded_fields else 'not applicable: V1 text part table absent',
        'session_message.data':'exact seeded projected user text/time payloads; row id and type are separate columns' if ('session_message','data') in seeded_fields else 'not applicable: projected message table absent',
        'session_message.seq':'exact seeded seq values [1,4]' if ('session_message','data') in seeded_fields and any('seq' in record['record'] for record in fixture['records'] if record['table']=='session_message') else 'not applicable: session_message or its seq column is absent; source order is time_created,id',
        'nullable_session_json':'SQL NULL only where the declared nullable column is present; no object-valued seed',
        'other_payload_variants':'not seeded: assistant, tool, metadata, attachments, references, skills'
    }
    state['field_range_refs']={
        'project.sandboxes,project.commands':{'artifact':'representation-anchor-sources-draft.json:session_message_introduction.sources','capture':'project/sql.ts','scope':'state-specific field presence and nullability are fixed by this fixture specification and structural snapshot'},
        'message.data':{'artifact':'representation-history-ranges-draft.json','group':'ranges.'+range_lineage+'.ranges.v1_user_textpart_schema','paths':v1_range['paths'],'commit_count':len(v1_range['commits']),'state_values':'exact values and per-state producer refs are in seeded_encoded_values'} if ('message','data') in seeded_fields else {'status':'not applicable: message.data is absent from this fixture'},
        'part.data':{'artifact':'representation-history-ranges-draft.json','group':'ranges.'+range_lineage+'.ranges.v1_user_textpart_schema','paths':v1_range['paths'],'commit_count':len(v1_range['commits']),'state_values':'exact values and per-state producer refs are in seeded_encoded_values'} if ('part','data') in seeded_fields else {'status':'not applicable: part.data is absent from this fixture'},
        'session_message.data':{'artifact':'representation-history-ranges-draft.json','groups':[{'group':'ranges.'+range_lineage+'.ranges.writer_encoder_reader','paths':writer_range['paths'],'commit_count':len(writer_range['commits'])},{'group':'prefix_to_target.'+range_lineage+'_to_target.ranges.writer_projection','paths':projection_range['paths'],'commit_count':len(projection_range['commits'])}],'identity':'writer omits row id/type and reader rebuilds them from columns'} if ('session_message','data') in seeded_fields else {'status':'not applicable: session_message.data is absent from this fixture'},
        'session_message.seq':{'presence':'seq is a separate row column; exact values are fixture-specific','ordering':'seq'} if any('seq' in record['record'] for record in fixture['records'] if record['table']=='session_message') else {'status':'not applicable: no seq column; ordering is time_created,id'}
    }
    if state['lineage'] in preprojection and 'message' in declared_tables and 'part' in declared_tables and 'session_message' not in declared_tables:
        preprojection[state['lineage']].append(state['schema_id'])
matrix['seeded_field_contracts_K']={
    'project.sandboxes':{'exact_seeded_text':'[]','decoded_value':[],'source_capture':'private-sources/anchors/session_message_introduction/packages/core/src/project/sql.ts.txt','field_contract':'SQLite JSON text typed as string[]; seed is the empty array; no array-item variant is claimed.','coverage':'State-level applicability is explicit on every matrix row; source declaration is pinned to the shared introduction anchor.'},
    'project.commands':{'exact_seeded_text':'{"start":"echo synthetic"}','decoded_value':{'start':'echo synthetic'},'source_capture':'private-sources/anchors/session_message_introduction/packages/core/src/project/sql.ts.txt','field_contract':'Nullable SQLite JSON text typed as an object with optional start string; seed has start string. When the column is absent, no row value is asserted.','coverage':'State-level applicability is explicit on every matrix row; source declaration is pinned to the shared introduction anchor.'},
    'message.data':{'exact_seeded_value':v1_data,'row_identity':{'id':'msg_sf_v1','type':'user','created':120,'updated':121},'range_group':'v1_user_textpart_schema','field_contract':'V1 user schema fields role, time.created, agent, model.providerID and model.modelID; row id/type/timestamps are outside JSON. The selected fixture contains only user and text part variants.'},
    'part.data':{'exact_seeded_value':{'type':'text','text':projected_data['text']},'row_identity':{'id':'prt_sf_text','message_id':'msg_sf_v1','created':120,'updated':121},'range_group':'v1_user_textpart_schema','field_contract':'Text part discriminator/type and text only; part id, message_id and timestamps are row columns.'},
    'session_message.data':{'exact_seeded_values':[projected_data,{'text':'Later synthetic message','time':{'created':125}}],'row_identity':[{'id':'msg_sf_projected','type':'user','created':120,'updated':121},{'id':'msg_sf_later','type':'user','created':125,'updated':126}],'sequence_column':'seq is included in each fixture row only when that endpoint declares it; ordering falls back to time_created,id when absent.','range_groups':['writer_encoder_reader','writer_projection'],'field_contract':'Writer JSON omits row id/type; reader reconstructs them from separate columns. These are the only seeded projected values.'},
    'nullable_session_json':{'seed_value':None,'meaning':'SQL NULL for present nullable session JSON fields; no populated object contract.'},
    'early_v1_prefixes':preprojection,
    'range_sources':'Exact named history groups and their commit membership remain in representation-history-ranges-draft.json. No other history metadata values are treated as range groups.'
}
matrix['seeded_field_contracts_K']['project_capture_provenance']=[source for source in anchors['session_message_introduction']['sources'] if source['path'] in ['packages/core/src/project.ts','packages/core/src/project/sql.ts']]
matrix['seeded_field_contracts_K']['early_v1_prefixes']['counts']={'current':len(preprojection['current']),'historical':len(preprojection['historical'])}
for state in matrix['states']:
    if state['schema_id'] in preprojection['current'] or state['schema_id'] in preprojection['historical']:
        state['early_source_range_id']='preprojection-user-text-project-v1'
matrix['early_source_range_evidence']={
    'id':'preprojection-user-text-project-v1',
    'source_commit_bounds':{'first_migration_add':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','last_preprojection_migration_add':'6002500bc0a65aab3da7310797b5498ac0dae18c'},
    'applicability':'The same fixed source row recipe is checked at both source-tree bounds for the explicit 13 current and 13 historical pre-projection prefix IDs above. Per-prefix structural snapshots and fixture records govern column presence; no absent field or later projection table is retroactively asserted.',
    'endpoint_sources':[
        {'path':'packages/opencode/src/session/message-v2.ts','first':{'commit':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','git_blob':'178751a2227a3fe3b65cb709c0ca1dfc6e5f8ce4','sha256':'70fd6a9482f0c2e270d24da8593bfc5ac706c912fcaaae4eddc25177bde6ba87','lines':{'TextPart':[99,114],'User':[345,369]}},'last':{'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','git_blob':'980dd4da844ff139e71bf5ad4a28c37ac9cbfbba','sha256':'2e248c8db38b68844e746b1ab28a69edb1488cb669580b81e19fe61c223dd48a','lines':{'TextPart':[106,122],'User':[374,400]}}},
        {'path':'packages/opencode/src/session/prompt.ts','first':{'commit':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','git_blob':'f705f209aa9a2e11052209aac7dcf23b0a4a6079','sha256':'7958be40bfc6f2a3c0f381c8637b262ed3b153006ecfb9dc8fbac3aa8925543a','lines':{'ordinary_user_info':[952,965]}},'last':{'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','git_blob':'508c72cc8fd9a915fe7a250f1d7bd4a4e414227a','sha256':'1fbee923e9d16086833343055efd7f12eb61728b7f8a25636d95afcdc4a792df','lines':{'ordinary_user_info':[940,953]}}},
        {'path':'packages/opencode/src/session/session.sql.ts','first':{'commit':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','git_blob':'9c5c72c4c578bc7ae29fd25af2180b3a36888ece','sha256':'dbd95e80c53890cacddf41924f4a7067eb0845967de899a562a473ba51fc966d','lines':{'message_data':[37,47],'part_data':[50,61]}},'last':{'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','git_blob':'35ed8fdda48aadd4d009980942233064110cc536','sha256':'5b8d0e17815c8c63cdaa2f4a968508707184464aaa2fd7adf71fe69ffc5c03de','lines':{'message_data':[47,59],'part_data':[61,74]}}},
        {'path':'packages/opencode/src/project/project.sql.ts','first':{'commit':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','git_blob':'12373244f572affdb1d1e8b1d6e0caaa180739a8','sha256':'cf25f0021f0add70c868ce91251b86ed8cc00929bb7fc986283cdeb5e482ac88','lines':{'project_json_columns':[4,15]}},'last':{'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','git_blob':'2d486114a368b5e9ff482503b241b02f8143f2ca','sha256':'d0b7f335c226e69fc6dd7e52319f36e36afc9910bfe17748f5b3981120eaf54c','lines':{'project_json_columns':[4,17]}}}
    ],
    'storage_writer_transition':{'change_commit':'b0017bf1b96ef14fc1ecf91c0b9c4b18e2dfea71','paths':['packages/opencode/src/session/index.ts','packages/opencode/src/session/projectors.ts'],'first_writer':{'commit':'6d95f0d14cbd83fc8b7775f77ba39ab2881008f3','path':'packages/opencode/src/session/index.ts','git_blob':'5f889385ca8e5954a057e267b718b3f0ffb064dc','lines':{'updateMessage':[563,574],'updatePart':[626,642]}},'last_writer':{'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','path':'packages/opencode/src/session/projectors.ts','git_blob':'fb8354dda11f2f4b216dd0228b051b523b477cda','lines':{'message_updated':[88,98],'part_updated':[119,129]}},'conclusion':'Direct Session.updateMessage/updatePart inserts moved to SyncEvent.project. Both sides strip message id/sessionID and part id/sessionID/messageID into row columns and persist the remainder as data; the fixed JSON fields are unchanged.'},
    'field_change_history':{
        'message_v2_schema_commits':['574b2c21708baf872faa358152c1fa705437aa6c','ed802fd121c46dd4efc3b87e7bf4865b630ccb21','1593c3ed16369001f24252d0091092da8db26bf3','e89543811ca02067732b9ae6637bc1c1572dc7c1','fa623964a262958f1225afef1e4b286b682ea19f','df0c1f649c306bd1c125c0b532bd17b76bf888c0','2ae64f426b7d210f64151124a3b7d729f28af7ca','51d8219c46f902b90cee716f3b8475e163e21e7c','8b9b9ad31ee715301613f7254424590f0cc8805b','c29392d0857f11208753bd95be76c6069c070289','1f94c48bdd7ea69f05574ae90f20436a801c9ca2','26fb6b87882fa054b69463be75ffef1cdeda2629','7123aad5a8c8957ee5ae34a0d82c9e6800f7109e','b0017bf1b96ef14fc1ecf91c0b9c4b18e2dfea71','9457493696b3b7136c743e6de9e50977ae1e6f8c','c45467964ceec5de229ddab4ff6889b26dbab103','be20f865ace5831ea7c6e79a05a2b4cec3923b27'],
        'prompt_producer_commits':['51d8219c46f902b90cee716f3b8475e163e21e7c','3dd09147c2958cbb16bbe6ada43107a3c00ed8b6','577139c62606630fee8e82ec2021f71e66d54b1f','c5fb6281f05949f9928673d0045de411d24e0e20','40358d60a025ad50d8a55443cbd48b1102c5d488','d9d5a0615e2fbfc702bbb8eca2557868b053a3aa','8bdcc22541e074be668093734fc3bcc4191dc705','2bdd279467632ab048c39c5dbaadee1ee33dc510','463318486f94fa20e8d864d77708a347fa8423e3','1f94c48bdd7ea69f05574ae90f20436a801c9ca2','181b5f62361a6ce2d0a6b3e0ba266ed50a6dd1ab','c5442d418dd94fdd0d719962e4e3cd9e029e79f5','c33d9996f0e630d15b6e40b9a1feb578e991561a','fee3c196c51329dec4a93095fc01a85d9e7b5dbb'],
        'storage_writer_commits':['18538e359b22ff52231766b6880d70a9bdf9a063','f7d4665e4091c88c2fde0f9db70d6333f83b86fd','913120759afccbfaeefaf12ead0929deb522ffae','bd53b651a305dd62ffbb5b5a333394df36bb20ab','8864fdce2f21261909f169a369fa0c3ba44ca85c','b0017bf1b96ef14fc1ecf91c0b9c4b18e2dfea71','79b5ce58e9d3ad940330c2fd82784a4d8b7e004d'],
        'project_json_field_changes':[]
    },
    'reviewed_field_changes':[
        {'commit':'c45467964ceec5de229ddab4ff6889b26dbab103','path':'packages/opencode/src/session/message-v2.ts','effect':'providerID/modelID changed from plain strings to branded string schemas; seeded JSON values remain strings.'},
        {'commit':'1f94c48bdd7ea69f05574ae90f20436a801c9ca2','paths':['packages/opencode/src/session/message-v2.ts','packages/opencode/src/session/prompt.ts'],'effect':'optional variant moved into model.variant; this fixture does not seed variant; providerID/modelID, role, created, and agent remain.'},
        {'commit':'fa623964a262958f1225afef1e4b286b682ea19f','path':'packages/opencode/src/session/message-v2.ts','effect':'TextPart schema library changed; discriminator text and string text field remain.'},
        {'commit':'e89543811ca02067732b9ae6637bc1c1572dc7c1','path':'packages/opencode/src/session/message-v2.ts','effect':'User/Part schemas moved from Zod to Effect Schema; fixed User and TextPart fields remain.'},
        {'commit':'6002500bc0a65aab3da7310797b5498ac0dae18c','path':'packages/opencode/src/project/project.sql.ts','effect':'icon_url_override was added; sandboxes and commands JSON declarations unchanged. Earlier fixtures include columns only when their own endpoint DDL declares them.'}
    ]
}
write('representation-state-matrix-draft.json',matrix)
public_ops=read('public-operations-draft.json')
public_ops['fixture_specific_binding']={
    'fixture_source':'fixture-specifications-draft.json; each fixture public_operations_K.source_session_ids is the exact export/list set for that fixture.',
    'export_comparison':'Canonical HTTP then explicit-ID CLI export is compared with that fixture\'s source_application_outcomes_K and expected_application_mapping_K; message IDs, text/time data and order are fixture-specific.',
    'session_list':'Compare membership with the exact IDs in that fixture; do not assume a fixed number of sessions.',
    'absent_id':'ses_sf_absent; expected HTTP 404 and no new Session.',
    'payload_scope':'Fixed user/text seed only; no file payload or assistant/tool union expectation.'
}
public_ops['source_cli_binding']={
    'environment_variable':'ROOT_TUI_COMMAND_JSON',
    'argv':['/home/btnt51/.bun/bin/bun','--no-env-file','--preload','/home/btnt51/ai/opencode/rust/target/v2-baseline/node_modules/.bun/@opentui+solid@0.5.10+b80727ad73327db2/node_modules/@opentui/solid/scripts/preload.js','/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/cli/src/index.ts'],
    'version_check_args':['--version'],'version_check_stdout':'opencode vlocal\n',
    'service_control_args':[['service','set','hostname','127.0.0.1'],['service','set','port','OWNED_NONZERO_PORT'],['service','set','password','mcp-list-test-password'],['service','start'],['service','status'],['service','stop']],
    'session_export_args':['session','export','SESSION_ID'],
    'preflight':'Execute ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON alone as supplied; do not append it to this argv.',
    'workcopy':'Use ROOT_TUI_SOURCE_RUNTIME_JSON; copy its hashed bunfig/tsconfig bytes to fresh owned cwd, symlink its B/packages/cli/node_modules projection, and pass no inherited credentials or dotenv.'
}
public_ops.pop('unresolved_required_binding',None)
public_ops['runtime_supplied_binding']={'variable':'ROOT_TUI_SOURCE_RUNTIME_JSON','required_fields':['bunfig_path','bunfig_sha256','tsconfig_path','tsconfig_sha256','node_modules_path'],'source':'specs/rust-m0r1-source-runtime.md','status':'Invocation-supplied exact paths and hashes; validate them before constructing the disposable workcopy.'}
public_ops['next_profile_two_file_setup']={
    'data_root':'XDG_DATA_HOME/opencode under the owned disposable roots; never use a live production data directory.',
    'source_database':'XDG_DATA_HOME/opencode/opencode-next.db; source CLI opens it readonly through nextPath(Global.Path.data).',
    'destination_database':'XDG_DATA_HOME/opencode/opencode-local.db; use the vlocal P build, leave OPENCODE_DB and OPENCODE_DISABLE_CHANNEL_DB unset.',
    'destination_fixture_state':'Create current baseline target DDL and complete current migration ledger from the pinned snapshot. Keep the legacy session table present but empty; seed kv key migration.v1-v2 with {"phase":"sessions"}. Phase completed is an early-return and must not be seeded.',
    'construction_and_start_order':['Create exact next full/minimal source database at opencode-next.db with its declared project/session/session_message rows.','Create exact initialized local destination at opencode-local.db with the target schema, complete migration ledger, empty legacy session table, and unfinished sessions progress row.','With both owned files present, launch the local managed service using ROOT_TUI_COMMAND_JSON plus the documented service args. Database.layer applies/skips schema migrations before the server merges V1Migration.layer.','V1Migration.layer starts run immediately; run sees sessions progress and the legacy session table, opens opencode-next.db readonly, imports next projects/sessions/messages before processing legacy session rows, then stores completed.','After health readiness, poll GET /api/experimental/migration/v1 until status completed; fail on status error or a 90-second migration deadline, then perform public exports.'],
    'source_order_refs':['packages/core/src/database/database.ts:47','packages/server/src/routes.ts:186','packages/core/src/database/v1-migration.bun.ts:505-520','packages/core/src/database/v1-migration.bun.ts:534-580','packages/core/src/database/v1-migration.bun.ts:1130-1134','packages/protocol/src/groups/migration.ts:17-27'],
    'runtime_executed':False
}
write('public-operations-draft.json',public_ops)
write('inventory-draft.json',{'status':'phase-A draft; independent review and qualification required; story remains in_progress','requirements':['SF01','SF02','SF03','SF04','SF05','SF06'],'evidence_kind':'K','runtime_established':False,'equivalence_policy':'retain every typed endpoint; no DDL-hash-only coalescing','states':snapshots,'initialization':{**next(s for s in index['states'] if s['lineage']=='initialization'), 'admission':{'classification':'supported-declared','conditions':['no nonunderscore application tables; underscore embedder tables ignored'],'evidence':cite('current',J,26,56)},'preservation':{'classification':'unestablished','retained':[],'reset_or_dropped':[]},'fixture_spec_id':None,'unresolved_facts':['N: empty bootstrap runtime not run; this is not a positive nonempty fixture']}})
print(json.dumps({'fixture_specifications':len(fixtures),'inventory_states':len(snapshots),'representations':len(representations),'transforms':len(transforms)}))
