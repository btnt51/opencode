# Legacy shell, SDK and TUI entrypoints

The [catalog](evidence/rust-m0r5-legacy-entrypoints/catalog.json) contains 18 declaration leaves and the types they reference. It preserves 15 export dispositions across the pinned plugin and SDK packages.

PluginInput receives a BunShell binding. The host supplies Bun.$ when available, and the plugin manifest has no public shell subpath. The shell types declare the template tag, shell modifiers, Promise conversions, output and error shapes.

The Legacy SDK exposes client, server, composed application and TUI constructors. The client returns an OpencodeClient. The server wrapper defaults to localhost address 127.0.0.1, port 4096 and 5,000 milliseconds for startup. The server and TUI wrappers launch the opencode executable. Server startup returns a URL and close handle, and the TUI returns a close handle and inherits stdio.

The plugin TUI subpath is a related interface that uses SDK/v2 and OpenTUI types. It retains the optional deprecated command interface with its register, trigger and palette replacements. The Legacy CLI root command accepts an optional project and uses its worker and host facade.

The source declarations describe these entrypoints and constraints. Runtime, terminal, shell and process effects and unchanged-plugin compatibility are owned by M0.54.
