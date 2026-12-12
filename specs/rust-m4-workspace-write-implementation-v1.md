# 5-016 / M4.08.r01 — реализация v1

**FSWRITE01.** Явный `agent --filesystem-policy ABS_JSON`, точный документ `{"enabled":true}`. Корень берётся из текущего `--directory`. Режим принимается только на Linux с logical accounting, tool policy write и без конфигурации formatter. Неверный документ, путь или комбинация отклоняются с `INVALID_ARGUMENTS` до READY. При отсутствии опции применяется прежний trusted режим. Существующий normal HTTP transport передаёт этот аргумент агенту.

Включённый профиль позволяет tool `write({path:"notes/allowed.txt",content:"M057_ALLOWED\n"})`. Создаётся недостающий родитель и файл с точными байтами. Native output — `{operation:"write",target:ABS_TARGET,resource:"notes/allowed.txt",existed:false}`; model text `Created file successfully: notes/allowed.txt`, isError false.

**FSWRITE02.** Scope — нативные write/edit. Независимая policy проверка идёт до чтения preview и mutation. Требовать лексическое вхождение и вхождение разрешённого канонического предка в workspace. Fail closed при ошибке разрешения существующего пути. Missing parent внутри workspace допустим. Preserve trusted paths и permission checks. Учитывать enabled profile при проверке совместимости managed recovery, включая отсутствие поля в старом trusted claim. Существующие границы нормализации и scoped check использовать по пригодности.

**FSWRITE03.** Связать completion/history/provider по call ID; два запроса и `WRITE_DONE`, свежий запрос и `NEXT_DONE`. Сверить bytes независимо и сохранность остальных entries, проверить закрытие.

Исходный К — pinned Original 2.3.2 `sandbox.ts`, `file-access.ts`, `file-write.ts`, `tool/plugin/write.ts`. Принятый Н M0.57.r01 проверяет прежний Sandbox service напрямую. Повторить ровно одну текущую модельную запись с `sandbox:true`, без formatter. Production paths — `rust/cli/src/agent.rs`, `agent/filesystem_policy.rs`, `agent/write.rs`. Не вводить процессный или сетевой механизм. Требуются targeted checks, trusted-write regression, Rust build/fmt/test/clippy, canonical check и независимое ревью.
