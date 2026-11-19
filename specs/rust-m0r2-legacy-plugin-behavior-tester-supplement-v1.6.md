# Legacy natural plugin lifecycle public tester supplement v1.6

1-078 / M0.54.r02, attempt7. Requirements NL01–NL06.

- **NL01.** Legacy historical-lock/Bun1.3.14, one real owned file-plugin in the runtime. Scope legacy-plugin:hook:config, legacy-plugin:hook:event and legacy-plugin:hook:dispose.
- **NL02.** Public config callback sees model fixture/model. Selected event callback receives event id/type/properties. Async dispose writes a marker at completion. No manual callback calls.
- **NL03.** Initialize host twice, observe config once. Publish nondurable type test.legacy.lifecycle with MATCH at owned plugin directory, OTHER at different owned directory, and GLOBAL without location. All have actual publication IDs. The plugin observes exactly MATCH with corresponding id/type/properties.
- **NL04.** Dispose instance; marker already present when the operation returns. Repeat disposal, then publish AFTER at the same directory using live publisher. Publication succeeds and there is no extra callback.
- **NL05.** Trace is config(fixture/model), event(MATCH), dispose. Counts publications4, config1, matching event1 and dispose1. Selection is limited to this event type and directory.
- **NL06.** Actual case “observes loaded legacy plugin config event scoping and disposal” 1 pass, 0 fail, 30s/180s. Binding and generated fixture identities stable, natural exit/reap, private root removed. Keep unsuccessful or incomplete evidence visible. Other hooks, error variants and user plugin corpus remain open.
