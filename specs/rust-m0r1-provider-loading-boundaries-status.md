# M0.31.r04 — Provider/media loading boundaries

Попытка2/14:16механических проверок PASS; публичная QA PASS (DYN03/DYN06); final review CLEAR.
Попытка1 не принята: исправлена полнота SDK-DISPATCH cache contracts.
270source+4manifest,123scoped sites/31files,239no-site findings;27boundary contracts.
46builtin import targets имеют source mappings;43provider namespaces и46entrypoints
различаются. 283raw identities;55sourceanchors. Остальные26contracts неизменны.
[Перечень](rust-m0r1-provider-loading-boundaries-reference.md).

Только исходный контракт К; runtime/auth/install/network/platform/compatibility
не проверялись. Два AISDK value caches имеют scope Location; language hit пропускает
marker/options/hooks, SDK hit — runSDK. SDK сохраняется до language construction.
UtildefaultBun/pluginsourceNode. Externalruntimeavailability остаётся unobserved.
M0.31 partial; r04 принят; далее M0.31.r05. M0 остаётся29/65,
matrix968/1/969,193parents42/58/93; native/Rust не приняты.
