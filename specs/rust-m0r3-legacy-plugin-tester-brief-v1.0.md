# M0.35.r03 public tester brief v1.0

LP01 verifies exactly 35 leaves, grouped as 21 hook, 2 option, 7 entrypoint and 5 tool records. Verify both Legacy import exposures, the related TUI disposition and the four V2 dispositions.

LP02–04 compare each leaf by id against oracle.leaves. Compute SHA-256 of the exact UTF-8 signatureText. Verify category, publicPath, optional, typeRefs, constraintIDs and importPaths. Compare each typeGraph record to oracle.typeGraphSha256 using its canonical JSON recipe. All typeRefs must resolve locally or through externalRefs. All hooks are optional, with 18 callable declarations and the tool, auth and provider containers.

LP05 manually checks the published registration, options, loading, dispatch, tool and delegation constraints. The open option dictionary has no closed list of keys. Structured registration and legacy fallback are distinct.

LP06 verifies the public graph retains the Auth and tool data shapes, imported SDK namespaces and external dependency dispositions. K is documentary and the fact flags show no runtime or unchanged-plugin compatibility observation. Whole parent, M0 and epic flags remain false.

Read only manifest decode entries and permitted formats. Hash-only paths may be read as bytes for hashing. No app calls, compilation, test files or writes are needed. Return a plan before checking, use the exact public identifiers and read scope prose manually.
