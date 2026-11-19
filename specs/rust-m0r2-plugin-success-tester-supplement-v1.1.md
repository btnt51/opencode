# Public SDK echo operation supplement v1.1

US04/US06. The coordinator provides two separate owned runner directories, options, module bindings, frozen fixture bytes and marker paths. Use {directory: workspaceDirectory} for the public location.

Promise public flow uses OpenCode from @opencode/sdk and Rpc from @opencode/plugin. Await creation, fixture registration, and list at the supplied location until the exact fixture ID reports active. Invoke echo with {"text":"hi"} through sdk.rpc(definition). Await sdk.close() even when a public operation fails. The successful cleanup marker is read after close returns.

Effect public flow uses OpenCode from @opencode/sdk/effect and Rpc from @opencode/plugin/effect. Run scoped acquisition, registration, list and echo with Effect. The successful cleanup marker is read after the scope finishes. Record disposal markers at the start and end of actual disposal.

Both definitions use fixture.m1c.legacy with an echo method and empty events. Promise uses empty schemas, Effect uses Schema.Unknown. Successful output is exactly {"text":"hi"}. The workspace cleanup-marker must contain done after disposal. Processes exit zero, fixture hashes match, and owned roots are independently cleaned. Activation and call are bounded by 20 seconds; disposal by 10 seconds. Evidence applies only to the exact fixture-bound methods.
