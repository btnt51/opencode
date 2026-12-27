# A13 v1.0 · M5.09.r.agent.transform.transform-order
Текущая строка только A13. В rust/target/seq-refactor-worktree на epic-six проверить передачу Promise контекста и регистрацию. Только при подтверждённом расхождении менять rust/bridge-host/{main,sdk}.ts или нужный транспорт rust/cli/src/. Тесты, документы и запуск проверок у других владельцев. При соответствии ничего не менять.
A2-01. Неизменённый плагин Promise через await ctx.agent.transform получает регистрацию с асинхронным dispose. Синхронные A,B,C через update задают описание A и дописывают B,C. get/list дают ABC и текущее расположение.
A2-02. reload воспроизводит A,B,C по порядку, результат ABC.
A2-03. dispose B даёт AC. Повтор безопасен. reload вызывает A,C и оставляет AC.
A2-04. RPC возвращает наблюдения. instance.dispose и close дают EOF и успешный выход. Linux ARM64, изоляция M4.
M5.09.r000, 6-011 /tasks/7. К по State.create, адаптеру Promise и host версии 0cb1d0f04eade50562487292f53f5146cb07734d. Н по M0.53 server-registry-v232/runtime50/result.json и stock-v232/registry-17.json.gz /passed/0 (регистрация, replay, снятие). Наблюдения на ec718a9f9ea590753fd6c88721eff165a9c8a7b7 связаны с выпуском актом перечня. Новый запуск Original не требуется.
