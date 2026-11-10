# Public input annex v0.3 — exact debug extension

All JSON files: UTF-8, trailing LF, mode0600. Fresh state per case; default global
directory /sandbox/config, CWD /sandbox/cwd; no explicit/inline/disable settings
unless listed. Observe server launch, config+agent HTTP, config+agents CLI, then
config+agent HTTP again. Inputs only; outputs remain unknown.

## E01

Server environment OPENCODE_CONFIG_DIR=/sandbox/custom-config,
OPENCODE_CONFIG=relative/explicit.json,
OPENCODE_CONFIG_CONTENT={"username":"owned-inline"},
OWNED_DEBUG_PRESENT=owned-env. OWNED_DEBUG_ABSENT must be absent.

/sandbox/custom-config/opencode.json:
```json
{"username":"owned-custom"}
```
/sandbox/cwd/relative/explicit.json:
```json
{"username":"owned-{env:OWNED_DEBUG_PRESENT}-{env:OWNED_DEBUG_ABSENT}","providers":{"owned":{"body":{"file":"{file:./owned-text.txt}"}}}}
```
Referenced /sandbox/cwd/relative/owned-text.txt bytes are LF, two spaces, then
`owned "quoted" \ path`, two spaces, LF (one literal backslash).

## E02-new / E02-legacy / E02-precedence

Copy P03 layered username inputs/environment with explicit source SHA links.
New: OPENCODE_CONFIG_PROJECT_DISABLE=1, legacy absent.
Legacy: new absent, OPENCODE_DISABLE_PROJECT_CONFIG=TrUe.
Precedence: OPENCODE_CONFIG_PROJECT_DISABLE=0,
OPENCODE_DISABLE_PROJECT_CONFIG=true. Fresh server per subcase.

## E03

/sandbox/config/opencode.json:
```json
{"username":"owned-kept","shell":7,"owned_unknown":"owned-drop"}
```
/sandbox/config/opencode.jsonc: `[1]` plus LF.
/sandbox/opencode.json:
```json
{"username":"owned-security","sandbox":{"network":{"surprise":true}}}
```
/sandbox/cwd/opencode.jsonc:
```jsonc
// owned comment
{"username":"owned-jsonc","snapshot":false,}
```

## E04

/sandbox/config/opencode.json:
```json
{"default_agent":"zeta","agents":{"build":{"disabled":true},"alpha":{"mode":"subagent","hidden":true,"system":"owned-global","description":"owned-global"},"zeta":{"mode":"primary"},"plan":{"description":"owned-plan","request":{"headers":{"Authorization":"owned-agent-header"},"body":{"token":"owned-agent-body"}}}}}
```
/sandbox/cwd/.opencode/opencode.json:
```json
{"agents":{"alpha":{"description":"owned-project","request":{"headers":{"X-Owned":"owned-project-header"}}}}}
```

## E05

Global JSON `{}`. Markdown files have opening/closing --- frontmatter with
newline-separated fields, blank line before body, trailing LF:

| Path | Frontmatter | Body |
| --- | --- | --- |
| /sandbox/config/agents/owned.md | description: owned-global; hidden: true | owned global body |
| /sandbox/cwd/.opencode/agents/owned.md | description: owned-project | owned project body |
| /sandbox/cwd/.opencode/agents/nested/leaf.md | mode: subagent | owned nested body |
| /sandbox/cwd/.opencode/modes/primary.md | mode: subagent | owned mode body |

This extension does not enlarge the proposed final21-case profile.
