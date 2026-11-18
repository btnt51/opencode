import json,hashlib,subprocess,datetime
from pathlib import Path
ROOT=Path('/home/btnt51/ai/opencode');OUT=ROOT/'specs/evidence/rust-m0r1-legacy-source-pin';RAW=OUT/'private-objects1';RAW.mkdir(parents=True,exist_ok=True)
PIN='e51fc3232e41bfaa73e7d324f0d40112337b04a0';DOC='3b0a75e90c37527de52ecd3221cf9401e8fce4b2'
def git(*args):return subprocess.run(['git',*args],cwd=ROOT,capture_output=True,check=True).stdout
def save(n,v):(OUT/n).write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n')
proof=[];raws={}
def source(path,claims,commit=PIN):
 raw=git('show',commit+':'+path);digest=hashlib.sha256(raw).hexdigest();blob=git('rev-parse',commit+':'+path).decode().strip();file=RAW/(digest+'.blob');file.write_bytes(raw);raws[path]=raw
 row={'path':path,'commit':commit,'git_blob':blob,'sha256':digest,'evidence_class':'К','claim_ids':claims}
 proof.append({'identity':row,'raw_path':str(file.relative_to(ROOT)),'raw_sha256':digest});return row
sources=[
 source('package.json',['LP03.root-dev']),
 source('packages/opencode/package.json',['LP02.manifest-package','LP03.package-dev','LP03.package-temporary','LP03.package-bin','LP03.package-exports']),
 source('packages/opencode/src/index.ts',['LP03.main-cli-source']),
 source('packages/opencode/src/temporary.ts',['LP03.temporary-tui-source']),
 source('packages/opencode/bin/opencode',['LP03.distribution-launcher-source']),
 source('packages/cli/package.json',['LP04.excluded-v2-cli']),
 source('packages/plugin/package.json',['LP04.plugin-export-lanes']),
 source('packages/sdk/js/package.json',['LP04.sdk-export-lanes'])]
support=[source('packages/plugin/src/index.ts',['LP04.plugin-root-v2-type-references']),source('packages/plugin/src/tui.ts',['LP04.plugin-tui-v2-facing'])]
corrob=source('specs/rust-m1d-implementation-brief.md',['LP01.limited-plugin-pin-corroboration'],DOC)
corrob.update(role='limited-plugin-subset-pin-corroboration',limits=['No whole-M0.35 acceptance.','No full legacy compatibility.','M1D supported plugin subset pin corroboration only.'])
rootpkg=json.loads(raws['package.json']);package=json.loads(raws['packages/opencode/package.json']);clipkg=json.loads(raws['packages/cli/package.json']);plugin=json.loads(raws['packages/plugin/package.json']);sdk=json.loads(raws['packages/sdk/js/package.json'])
tree,date=git('show','-s','--format=%T%n%cI',PIN).decode().strip().splitlines()
entries=[{'id':'root-dev','declaration':rootpkg['scripts']['dev'],'role':'main-cli'},{'id':'package-dev','declaration':package['scripts']['dev'],'role':'main-cli'},{'id':'package-temporary','declaration':package['scripts']['dev:temporary'],'role':'temporary-tui'},{'id':'package-bin','declaration':'opencode → '+package['bin']['opencode'],'role':'distribution-launcher'},{'id':'package-exports','declaration':'./* → '+package['exports']['./*'],'role':'wildcard-source-export'}]
lanes={'sdk':{'package':sdk['name'],'version':sdk['version'],'legacy_facing':['.','./client','./server'],'v2_facing':['./v2','./v2/client','./v2/gen/client','./v2/server','./v2/types']},'plugin':{'package':plugin['name'],'version':plugin['version'],'legacy_facing':['.','./tool'],'v2_facing':['./tui','./v2/effect','./v2/effect/integration','./v2/effect/plugin','./v2/promise'],'root_includes_V2_type_references':True,'tui_is_V2_facing':True,'whole_package_legacy_purity_claimed':False},'excluded_v2_cli':{'package':clipkg['name'],'version':clipkg['version'],'bin':clipkg['bin'],'legacy_baseline':False}}
limits={'version_authority':'package-manifest-only','matching_local_tag_established':False,'Original_executed':False,'runtime_qualified':False,'lifecycle_qualified':False,'compatibility_qualified':False,'whole_package_legacy_purity_claimed':False,'M1D_scope':'Supported plugin subset pin corroboration only.','later_owners':['M0.35.r02','M0.35.r03','M0.35.r04','M0.35.r05','M0.35.r06','M0.54'],'whole_M035_accepted':False,'whole_M0_accepted':False,'whole_epic_accepted':False}
draft={'schema_version':1,'task_id':'M0.35.r01','story_id':'story1-013','brief_version':'1.1','pin':{'commit':PIN,'tree':tree,'committed_at':date},'discovery_refs':['dev','origin/dev'],'package':{k:package[k] for k in ['name','version','private']},'entrypoints':entries,'lanes':lanes,'sources':sources,'supporting_sources':support,'corroboration':corrob,'limits':limits,'source_only':True,'new_Original_runs':0,'new_runtime_tests':0,'Original_modules_imported':False,'analysis_card':{'outcome':'Pin historical legacy source, declared version and entrypoint boundaries only.','evidence_class':'К','pin_selection':['Local dev and origin/dev matched the immutable source pin at preparation.','M1D selected the same historical commit for its limited supported plugin subset.'],'new_Original_needed':False,'reason':'No unresolved execution question is needed to identify source/version/entrypoint declarations.','no_behavior_inventory_or_compatibility_implementation':True}}
save('expected-draft1.json',draft)
save('source-proof1.json',{'task':'M0.35.r01','attempt':1,'source_pin':PIN,'documentation_pin':DOC,'objects':proof,'discovery_ref_resolutions':{x:git('rev-parse',x).decode().strip() for x in ['dev','origin/dev']},'local_tags_pointing_at_pin':git('tag','--points-at',PIN).decode().splitlines(),'source_only':True,'new_Original_runs':0,'Original_modules_imported':False,'captured_at':datetime.datetime.now(datetime.timezone.utc).isoformat()})
save('approved-public-values1.json',{'schema_version':1,'task_id':'M0.35.r01','pin':draft['pin'],'package':draft['package'],'entrypoints':entries,'lanes':lanes,'primary_paths':[x['path'] for x in sources],'supporting_claims':{x['path']:x['claim_ids'] for x in support},'corroboration_identity':corrob,'scope':'Source pin declarations only; no execution or broader acceptance.'})
print(json.dumps({'draft_written':True,'pin':draft['pin'],'primary_sources':len(sources),'supporting_sources':len(support),'corroboration':1,'entrypoint_declarations':len(entries),'new_Original_runs':0}))
