# Public source-development test operation — v1

This supplies test inputs, not production implementation. Immutable B is the selected
v2 baseline. Its dependency projection is B/packages/cli/node_modules.

Coordinator environment:

- ROOT_TUI_COMMAND_JSON: complete JSON argv array P (absolute Bun, no-env-file,
  approved preload, absolute CLI entry). Append only documented CLI arguments.
- ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON: COMPLETE argv array for source entry
  service status without explicit preload. Execute verbatim; do not combine with P.
- ROOT_TUI_SOURCE_RUNTIME_JSON: JSON object with bunfig_path, bunfig_sha256,
  tsconfig_path, tsconfig_sha256, node_modules_path. All paths absolute, hashes SHA256.
- ROOT_TUI_ARTIFACT_DIR: owned artifact output directory, outside disposable fixture root.
- OPENCODE_BUN: absolute supplied Bun executable for separate test-data JSONC parsing.

Create fresh owned cwd. Read supplied public fixture files and verify actual hashes.
Copy bunfig bytes to cwd/bunfig.toml and tsconfig bytes to cwd/tsconfig.json.
Create cwd/node_modules symlink to the supplied dependency path. Do this before
preflights. Reading provided fixtures and invoking public tools is allowed; inspecting
production dependency internals is outside the tester boundary.

Actual HOME and approved PATH remain. Isolate OPENCODE_TEST_HOME, OPENCODE_CONFIG_DIR,
XDG_CONFIG_HOME/DATA_HOME/STATE_HOME/CACHE_HOME and TMPDIR under owned roots. Set
LANG/LC_ALL C.UTF-8, TZ UTC, OPENCODE_DISABLE_AUTOUPDATE=1,
OPENCODE_DISABLE_MODELS_FETCH=1, GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL=/dev/null.
Do not inherit unrelated credentials/environment or dotenv. Synthetic credentials only
when the specific fixture requires them.

Run complete source-status argv from owned cwd/clean env: exit0, stdout stopped+LF,
empty stderr. Run P plus --version: exit0, stdout opencode vlocal+LF, empty stderr.
Record actual argv/cwd/sanitized env/runtime hashes/streams/exit/timeouts.

Bun.JSONC.parse(text) is a supplied public tool API. Parse owned snapshot bytes through
OPENCODE_BUN --no-env-file -e and JSON.stringify its result if needed. Parser output
is separate test data, not a CLI result; retain original bytes too. No parser-source
inspection or package installation is required. Invocation deadlines and any actual
server/PTY behavior are defined by the deliverable brief, not this companion.
