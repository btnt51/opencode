# Public tester brief v1 — M1H

Freshcontext, returnplanFIRST. Own packages/tui/test/rust-m1h-node-capture.test.ts,
fixture/node-capture.ts andCAPTUREONLYedits existingplugin-source.test.ts.
Neverproduction/dependencyreads, providers/secrets. Notalonepreserveothers.

M1H-01 SamegeneratedNodegraphscripts andALLoriginalassertions for suffixes empty,
?mode=plugin, ?mode=plugin#section. Exactresult:
{stdout:"node graph reload passed\n",stderr:"",exit:0}. Changeonlytestharness
capture: ordinarytemporaryregularfiles separate stdout/stderr, awaittermination,
readexactUTF8bytes. Preserveprobesource/expectedresult.

M1H-02 Isolatedfiles/invocation, boundedwaits, finallycleanupfiles/processes after
capture. Nonzero/timeout notsuccessfulemptyoutput.

M1H-03 BlackboxREALNode cases: console.log("out") -> "out\n"/""/0;
console.log("out");console.error("err");process.exitCode=7 -> "out\n"/"err\n"/7;
multiline/Unicodeexact; 2simultaneousdistinctisolatedoutputs. Do notpatchglobal
console/stdout, rewriteprobesintosynchronouswrites/removesuffixes/weakenassertions.

M1H-04 Node /home/btnt51/.nvm/versions/node/v24.21.0/bin/node, adddirectorytoPATH
fortestcommands existingprobesinvoke"node". Bun /home/btnt51/.bun/bin/bun.
No guessingproductimplementationfromcaptures.

M1H-05 Frompackages/tui newtestthen
bun test ./test/plugin-source.test.ts --test-name-pattern "Node reloads the local ESM graph" --timeout 30000
thenFULLretainedselection:
bun test test/plugin-toast.test.tsx test/plugin-source.test.ts test/plugin-discovery.test.ts test/feature-plugins/home-footer.test.ts
Keepall69cases. Actualcounts/publicfailuresreported; remaininggraphfailurebackto
analyst notalteredexpectations. Redirectactualfinaloutputs/tmp, rootcanreadany
rawfailurelogscontainingproductionsnippets; don'tcontaminateyourcontext.
