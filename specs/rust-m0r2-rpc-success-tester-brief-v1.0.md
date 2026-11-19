# Public native HTTP plugin RPC verification v1.0

RP01–06. Return a plan before editing. Own rust/e2e/tests/rpc-success/. Coordinator supplies the isolated persistent-profile wrapper and opaque pinned fixture. Use only authorized synthetic auth and public interfaces.

Poll GET /api/plugin?location%5Bdirectory%5D=<owned-workspace> until data contains fixture.m1c.legacy with state.status active. POST /api/rpc/fixture.m1c.legacy/echo at the same location with input from binding. HTTP200 body exactly {"output":<same input>}. Start hold with binding slow input on one connection. Wait for workspace/started-marker equal to started and the request still outstanding. Issue a separate echo with binding fast input. Require both 200 and their own exact outputs. Record actual timestamps and observed overlap.

After operations, close HTTP connections and server stdin EOF. Require workspace/cleanup-marker equal to done, exit0/reap/listener ECONNREFUSED, and outer root verification. Verify fixture source SHA and installed plugin/index.ts SHA before and after. No credential or raw diagnostics in report. Do not launch outside approved coordinator isolation.
