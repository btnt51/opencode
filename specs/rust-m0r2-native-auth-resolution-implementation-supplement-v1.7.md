# Implementation supplement v1.7

DR01–06,78oracles иproduction scope неизменны. Attempt7 unsuccessful review;
перед коррекцией reserve8. Tester owns только test directory.

Удалить fabricated model/provider types/casts. LLM builder может возвращать
exported Auth.Definition; callback создаёт concrete model и возвращает route.auth,
сохраняя construction/apply bindings. Opaque harness принимает operation callback
с RequestExecutor.Interface['execute'], возвращающий genuine Effect; concrete
models/requests inferred, route.generate/start/evaluate по реальному публичному kind.
Никаких any/unknown casts для обхода несовместимости.

Добавить standalone typecheck активного runner (canonical package graph его не
включает). Дополнительные allowed tester paths: собственные package.json/tsconfig.json
и import-only dependency symlinks. Archives исключены.

После изменений новый isolated78run с новыми hashes; runtime4 сохраняется исторически.
Первый failed gate STOP. Canonicalcheck иaffectedreview обязательны.
