# E6-A4 · tester · уточнение U3 v1.3

Сначала план. Сохранить прежние проверки и команды. В каталоге rust/target/seq-refactor-worktree/rust/e2e/tests/agent-context/ доступны файлы соответствующей строки и для A29 дополнительно a29-permissions.test.ts. Перед записью unit-теста прочитать .opencode/skills/unit-tests/SKILL.md управляющего дерева. Из продуктового rust/e2e координатор запускает bun test ./tests/agent-context/a29-permissions.test.ts. Публичный именованный импорт composeAgentPermissions из ../../../bridge-host/agent-permissions.

Для A29 и A31 с v1.0–1.2. Сохранить регрессии остальных строк.

U3.1. Именованный экспорт composeAgentPermissions(input: {before: readonly Rule[], after: readonly Rule[], directories: readonly Rule[], replaced: boolean}): {rules: Rule[], inherited: boolean}. Rule содержит строки action, resource, effect из allow|ask|deny. Входные массивы и объекты сохраняются без изменений.

U3.2. D = [W,…R], W = (*,*,allow), R — три правила чтения v1.0. G = (*,*,deny), X = (external_directory,*,deny), Q = (external_directory,*,ask). H — Q и четыре (external_directory,fixture-N/*,allow) с N от 1 до 4. При before=D, directories=H проверять точные результаты, разворачивая обозначенные группы в массивы.

| after | replaced | rules | inherited |
|---|---|---|---|
| глубокая копия D | true | W,H,R | true |
| G,W,R | false | G,W,H,R | true |
| копия W,X,R | true | W,H,X,R | true |
| G,R | false | H,G,R | true |
| D,Q,Q | false | W,H,R,Q,Q | true |
| W | true | W | false |
| X,Q,X | true | X,Q,X | false |
| пустой | true | пустой | false |

При directories=[] результат равен after, inherited=false. Не обращаться к файловой системе для проверки правил.

U3.3. В обоих CLI-сценариях A29/A31 проверить отдельно вставку G перед W, глубокую копию D со вставленным после W запретом X, добавление двух одинаковых Q. Третья регистрация после добавления только читает и видит D,Q,Q. После замены на [W] удалить агента и создать заново с тем же ID, удостовериться в D. Сверить публичные чтения, повторное применение и восстановление после снятия регистрации или закрытия области.

U3.4. Снимать значения аргумента fn и editor.get/list внутри синхронного callback. После выхода использовать снимки и ctx.agent.get/list. Ранее полученные ответы публичного чтения должны сохраняться при новом построении.
