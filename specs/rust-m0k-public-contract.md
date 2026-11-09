# Public contract v1.2 — M0K CLI declaration boundary

Bothbriefs incorporate thisschema/independentmatrix. Fixedbaseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Noapplication/runtime qualification.

## Schema and canonical bytes

Requiredrootkeys inthisorder,noadditionalkeys:
```text
schema_version,baseline_commit,commands,globals,runtime_inputs,sources,unresolved,
limitations,declaration_enumeration_complete,behavior_qualified,full_m0_complete
```
schema_version:"m0k/1";fullbaselinecommit; lastthree true,false,false.
Commandorderedkeys:{id,path,parent_id,name,aliases,children,description,params,source}.
Rootid cli:$,path[],parentnull;descendants cli:<slash-joinedpath>,parentmatchingID.
name:{resolution,value,fallback}; rootdynamic/null/opencode; otherliteral/name/null.
Description string|null. Aliases string[] declarationorder.

Parameterorderedkeys:
```text
id,key,kind,name,type,aliases,optional,default,choices,hidden,cardinality,schema,
transform,description,source
```
Localid <command-id>:param:<key>;global cli:global:print-logs,key/name print-logs.
kind flag|argument;type boolean|string|integer|choice|keyValuePair.
optional/hidden:boolean;default:{resolution,value}, absent/null orliteral/scalar;
no dynamicdefaults. choices orderedarray,empty nonchoice. cardinality null or
{modifier,min,max},modifier variadic|atMost|atLeast;omittedboundsnull.
schema nullorexactdeclaredexpressionstring;transform nullor
{resolution:"dynamic",error:<literalstring>};description string|null.
Source:{path,line},POSIXGit-relative/positive1-based firstdefiningexpressiontoken
(Spec.make,Flag/Argumentconstructor;expandedparamsretainsharedsource).
Sources:{path,blob}[] exactnineGitblobIDs. Unresolved:{owner_id,field,reason,source},
reason dynamic_declaration;EXACTroot name +pairurlparam transform.

commands lexicalID rootfirst;params preserveddeclaration+expansionorder;
aliases/choices preserved; sources path;unresolved(owner_id,field). Orderedkeys
above;JSON.stringify(document,null,2) semantics,UTF8,two spaces,onefinalLF.
Strings sortdirectlexical(no locale). runtime_inputs exactorder:
```text
root_name_build_override
version_build_value_or_local
channel_build_value_or_local
artifact_build_value_or_cli
```
limitations exactorder:
```text
framework_generated_options_and_parser_error_rendering_unqualified
local_option_inheritance_and_boolean_negation_unqualified
handler_defaults_environment_config_and_runtime_errors_unqualified
pair_url_transform_runtime_behavior_unqualified
cli_runtime_help_and_argument_validation_corpus_required_next
legacy_platform_and_remaining_m0_obligations_open
full_m0_m2_m3_remain_open
```

Ninepinnedsourceblobs,exactpaths:
```text
bun.lock
package.json
packages/cli/package.json
packages/cli/src/commands/commands.ts
packages/cli/src/framework/runtime.ts
packages/cli/src/framework/spec.ts
packages/cli/src/index.ts
packages/cli/src/services/updater.ts
packages/cli/src/version.ts
```
GlobalPrintLogs source packages/cli/src/commands/commands.ts:7. Globalbooleanfalse default,description
"Print logs to stderr (server logs require --standalone)",no alias/hidden/optional.

## Independent declaration matrix

Baretoken optionalstringflag;@token requiredstringarg;@token? optionalarg;
!token booleanflag explicitfalse default;i:token? optionalintegerflag;
kv:token optionalkeyvalueflag; key=CLIspelling unless key/name shown.
S expands !standalone,server;P expands !auto,!yolo(hidden),
!dangerouslySkipPermissions/dangerously-skip-permissions(hidden).
Aliases inparentheses;unlistedaliases/schema/transform/default absent,hiddenfalse.
Explicitdefault/cardinalityflags optionalmodifierfalse;ordinaryoptionalflags,
optionalinteger/keyvalue/markedchoiceflags optionaltrue. Positional/cardinality
args optionalfalse exceptexplicit?. replay(optionalboolean) hasabsentdefault.
Emptyrows no localparams. Commandpathwords separatedbyspaces; $root.

```text
$: S,P,@directory?,!continue(c),session(s),prompt
upgrade: @target?,choice:method(m)?=[curl,npm,pnpm,bun,yarn,vp,brew]
uninstall: !keepConfig/keep-config(c),!keepData/keep-data(d),!dryRun/dry-run,!force(f)
acp:
api: S,@request/"operation | method path"{variadic:1..2},data(d),header(H){atMost:null..100},kv:param
debug:
debug agents:
debug config:
debug paths: @choice:name?=[db,home,data,config,cache,state,tmp,bin,log,repos]
auth:
auth list: S,choice:format=[default,json];default="default"
auth login: S,@target?,method,answer{atMost:null..100}
auth logout: S,@target?,@credential?
auth switch: S,@target?,@credential?
mcp:
mcp list:
mcp add: @name,@command{variadic:0..null},url,kv:header,kv:env,!global
mcp auth: @name
mcp logout: @name
plugin:
plugin list: !builtin
plugin add: @package
plugin check: @target?
plugin update: @target?
plugin remove: @package
models: S
stats: S,i:days?,i:year?,!all,project,!models,!tools,!cost,!full,i:limit(default=5),!json
mini: S,!continue(c),session(s),!fork,replay(optionalboolean),i:replayLimit/replay-limit?,model(m),agent,prompt,!demo(hidden)
run: S,@message{variadic:0..null},!continue(c),session(s),!fork,model(m),agent,choice:format=[default,json];default="default",file(f){atMost:null..100},title,!thinking,P
session:
session list: S,i:maxCount/max-count(n)?,choice:format=[table,json];default="table"
session delete: S,@sessionID
session export: S,@session?,!sanitize
session import: S,@file,directory
service:
service start:
service restart:
service status:
service stop:
service get: @key?,@name?
service set: @key,@value,@nestedValue/env-value?
service unset: @key,@name?
reload: S
pair: url
serve: hostname,i:port?,cors{atLeast:0..null},!service,!stdio
```
Onlycommandalias upgrade->update. Local5schemas exact:
```text
stats.days: Schema.Int.check(Schema.isGreaterThanOrEqualTo(0))
stats.year: Schema.Int.check(Schema.isBetween({ minimum: 1970, maximum: 9_999 }))
stats.limit: Schema.Int.check(Schema.isGreaterThanOrEqualTo(1))
session.list.maxCount: Schema.Int.check(Schema.isGreaterThanOrEqualTo(1))
serve.cors: Schema.NonEmptyString
```
Onlytransform pair.url,dynamic,error:
```text
Expected an HTTP(S) server URL without credentials, query parameters, or a fragment
```
Counts:45nodes;121localparams=93flags+28args. Flagtypes:boolean44,string36,
integer6,choice4,keyValuePair3. Argtypes:string27,choice1. Local47explicitdefaults
(43false,one5,two"default",one"table"),57optional,7cardinality,10plainrequiredargs,
5hidden,16flagaliases. Oneglobalflagadditional. mini.replayLimithelp200 and
session.list.maxCounthelp100 are NOT explicitparserdefaults.

## Generator CLI

<BUN> --no-env-file <absolute-repo>/rust/tools/generate-cli.ts
[--check] [--output <path>]. Bothoptionordersallowed,eachonce. Outputnonempty,
notdashprefixed;rejectunknown/positional/duplicate/--help. Defaultartifact
rust/baseline.cli.json anchoredgenerator; explicitrelativepathagainstcwd;
parentsmustexist. Success0 silentstdout/stderr. Checkneverwrite;writeatomic,
no temporaryleftovers;failedoperationpreservedestination. Precedencearguments,
pinnedextraction,destination. FailuresoneexactstderrLF/emptystdout:

| Condition | Exit | Stderr |
| --- | --- | --- |
| Invalid arguments | 2 | error: usage: generate-cli.ts [--check] [--output <path>] |
| Required pinned Git unavailable | 1 | error: required baseline Git data unavailable |
| Unsupported/malformed required declaration | 1 | error: invalid baseline declaration |
| Missing check destination | 1 | error: artifact missing: <label> |
| Unreadable check destination | 1 | error: cannot read artifact: <label> |
| Check bytes differ | 1 | error: artifact differs: <label> |
| Write/missingparentfailure | 1 | error: cannot write artifact: <label> |

<label> exactsuppliedoutputargument,default rust/baseline.cli.json.
OpaqueCLI fixtures suppliedbycoordinator via OPENCODE_M0K_UNAVAILABLE_GENERATOR
(missingpinGitroot),OPENCODE_M0K_MUTATED_GENERATOR(pinavailable,localsubstituted).
Tester invokesabsoluteCLIpathswithoutreading/copyingproduction or modifyingreal
Gitobjects/files. Otherenv OPENCODE_REPO/OPENCODE_BUN absolute. Onlysyntheticnoise
keys mayvary; preserveHOME. No credentials/app config/provider/network/servicecalls.

## Mandatory immediate M0L runtime baseline

BeforeclaimingCLIerrors/parity: unchangedpinnedentrypoint help/root,upgrade/update,
run,stats,session list,pair;invalidchoices/missingrequiredargs/integer-schema bounds/
invalidpairURLs. Recordactualstdout/stderr/status/buildprovenance beforefreezing
expectations; nevervalidhandler-reachinginvocations. No documentedpublicparse-only
API; reconstructedparser/emptyhandlers don'tqualifyunchangedCLI. Entrypointinitializes
logging/listeners/servicelayers BEFOREparse; isolateallinitialization with private
OPENCODE_TEST_HOME,XDG,tempCWD,cleanenv,dotenvdisabled,telemetry/askpass/providerkeys
absent,boundedprocesses,networkdenied. PreserveHOME (neverrepurpose). Verifyisolation
honored beforeprobe. M0L is IMMEDIATEnext,notdeferredbehindothermetadata/newM3.
FullM0/M2/M3/plugin/runtime scope remainsopen.

## Source and ordering precision — v1.0

For unresolved rows use the owning record source: root command Spec.make source
for name; pair.url parameter Flag constructor source for transform. Name keys
resolution,value,fallback; defaultkeys resolution,value; cardinalitykeys modifier,
min,max; transformkeys resolution,error; Sourcekeys path,line; Blobkeys path,blob;
Unresolvedkeys owner_id,field,reason,source. Literalnames have valueequal lastpath
segment. Rootdescription is a declaredstring ornull likeothercommands. Parameter
description text is preserved asdeclared, notinterpreted into defaultvalues.

## v1.2 settled child-order/source amendment

Commandkeys are now id,path,parent_id,name,aliases,children,description,params,source.
children:string[] holds direct-childIDs in declarationorder; leaves[]. Commands
arraystilllexical/rootfirst. Publicmatrix roworder restrictedtodirectchildren is
EXACT expectedchildorder forroot,debug,auth,mcp,plugin,session,service; everyother
nodeleaf. Thus44edges,7nonleaf,38leaves,eachnonrootreferencedonce underparent.
Aliasupdate doesnotcreateadditionalnode. All121param/modifiercounts unchanged.
GlobalPrintLogs correctsource:{"path":"packages/cli/src/commands/commands.ts","line":7};
oldruntime.ts:7 was incorrect. Unresolvedsource remainsowningrecordsource.
Matrixdoesnotlistordinarydescriptionstrings/allsourcepositions: omissiondoesNOT
implynull. Testerchecksprovidedprojection+remainingfieldshapes;reviewercompares
EVERY description/source/blob reference to immutableGit. Fullruntime/errors stays
open; M0L immediatelynext, preserveHOME/verifyOPENCODE_TEST_HOME+XDG+CWD isolation.

## Expanded independent parameter-key projection — v1.2 clarification

No contractchange. The publicmatrix expands exactly as below (45nodes/121params).
S consumers15:$,api,auth/list,auth/login,auth/logout,auth/switch,models,stats,mini,
run,session/list,session/delete,session/export,session/import,reload. Semicolon
default annotations modify precedingformat choice ONLY, nevercreateparams;
i:limit(default=5) oneparam; parentheticalaliases/annotations nevercreateparams.
api.header/auth.login.answer/run.file atMost100 haveoptionalfalse;serve.cors
atLeast0 optionalfalse;all3variadicargs optionalfalse;mini.replay optionaltrue
withabsentdefault. Counts47literaldefaults/57optional/36stringflags unchanged.
```json
{
  "$": [
    "standalone",
    "server",
    "auto",
    "yolo",
    "dangerouslySkipPermissions",
    "directory",
    "continue",
    "session",
    "prompt"
  ],
  "upgrade": [
    "target",
    "method"
  ],
  "uninstall": [
    "keepConfig",
    "keepData",
    "dryRun",
    "force"
  ],
  "acp": [],
  "api": [
    "standalone",
    "server",
    "request",
    "data",
    "header",
    "param"
  ],
  "debug": [],
  "debug/agents": [],
  "debug/config": [],
  "debug/paths": [
    "name"
  ],
  "auth": [],
  "auth/list": [
    "standalone",
    "server",
    "format"
  ],
  "auth/login": [
    "standalone",
    "server",
    "target",
    "method",
    "answer"
  ],
  "auth/logout": [
    "standalone",
    "server",
    "target",
    "credential"
  ],
  "auth/switch": [
    "standalone",
    "server",
    "target",
    "credential"
  ],
  "mcp": [],
  "mcp/list": [],
  "mcp/add": [
    "name",
    "command",
    "url",
    "header",
    "env",
    "global"
  ],
  "mcp/auth": [
    "name"
  ],
  "mcp/logout": [
    "name"
  ],
  "plugin": [],
  "plugin/list": [
    "builtin"
  ],
  "plugin/add": [
    "package"
  ],
  "plugin/check": [
    "target"
  ],
  "plugin/update": [
    "target"
  ],
  "plugin/remove": [
    "package"
  ],
  "models": [
    "standalone",
    "server"
  ],
  "stats": [
    "standalone",
    "server",
    "days",
    "year",
    "all",
    "project",
    "models",
    "tools",
    "cost",
    "full",
    "limit",
    "json"
  ],
  "mini": [
    "standalone",
    "server",
    "continue",
    "session",
    "fork",
    "replay",
    "replayLimit",
    "model",
    "agent",
    "prompt",
    "demo"
  ],
  "run": [
    "standalone",
    "server",
    "message",
    "continue",
    "session",
    "fork",
    "model",
    "agent",
    "format",
    "file",
    "title",
    "thinking",
    "auto",
    "yolo",
    "dangerouslySkipPermissions"
  ],
  "session": [],
  "session/list": [
    "standalone",
    "server",
    "maxCount",
    "format"
  ],
  "session/delete": [
    "standalone",
    "server",
    "sessionID"
  ],
  "session/export": [
    "standalone",
    "server",
    "session",
    "sanitize"
  ],
  "session/import": [
    "standalone",
    "server",
    "file",
    "directory"
  ],
  "service": [],
  "service/start": [],
  "service/restart": [],
  "service/status": [],
  "service/stop": [],
  "service/get": [
    "key",
    "name"
  ],
  "service/set": [
    "key",
    "value",
    "nestedValue"
  ],
  "service/unset": [
    "key",
    "name"
  ],
  "reload": [
    "standalone",
    "server"
  ],
  "pair": [
    "url"
  ],
  "serve": [
    "hostname",
    "port",
    "cors",
    "service",
    "stdio"
  ]
}
```

## Reconfirmed v1.2 public facts before affected rerun

No contractrevision. mini keyreplayLimit hasCLI name replay-limit;session/list
keymaxCount hasCLI name max-count. IDsusekeys,notexplicitCLIspellings. Whenpinned
Gitdataavailable butLOCALcheckoutfiles substituted, generate0/silent/identical
bytes: thisisimmutability,notinvalidpinneddeclaration. MissingGitdata is separate.
Prepared defaultartifactexists; default --check is a safe read-onlypositive probe.
