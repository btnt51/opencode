# M0.29 — приёмка шести параметров mcp add

Принято на попытке **1/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/mcp-add-parameter-acceptance/review1.json). [Покрытие19вариантов и23случаев](rust-m0r1-option-mcp-add-parameter-qualification.json). Scope: name/command/url/header/env/global; исходные варианты сохранены.

Сопоставлены все обязательные измерения: выбранные значения/defaults, stdout/stderr/exit и изменения конфигурации. Успех задаёт строку MCP server/name/path и exit0; parser rejection выводит help в stdout, типизированную ошибку в stderr и exit1; mode/URL guard даёт ошибку в stderr и exit1 до записи. Тексты, форматирование и exit-путь связаны с фактическими исходниками; ни один новый поток не объявляется записанным.

Принятые help/missing-name/invalid-header/invalid-env подтверждены конкретными judgments исходного CLI, а не историческим leaf qualification=unproven. MCPADD12наблюдений подтверждают7write outcomes,5ошибок и сохранность снимков. Различия новых литералов покрыты детерминированными преобразованиями.

| Параметр | Варианты | Основные границы |
| --- | --- | --- |
| name | 3 | omission/default, explicit, empty/missing или repeated/malformed/boolean forms |
| command | 4 | min0/maxunbounded; zero/noURL modefail; one/many/empty operands |
| url | 3 | omission/default, explicit, empty/missing или repeated/malformed/boolean forms |
| header | 3 | omission/default, explicit, empty/missing или repeated/malformed/boolean forms |
| env | 3 | omission/default, explicit, empty/missing или repeated/malformed/boolean forms |
| global | 3 | omission/default, explicit, empty/missing или repeated/malformed/boolean forms |

У command нет представимого нарушения числа аргументов вне [0,∞); только эта часть варианта неприменима. Ошибка при отсутствии и URL, и команды отдельно покрыта, не скрыта этим N/A.

После CLEAR повышены ровно6parameter residuals:869→875принятых,100→94открытых,remainingparameters97→91. Wholecommands/profiles0; M0.29partial и M0:28/65. [Сверка проекции](evidence/rust-m0r1-option-auth-mcp/mcp-add-parameter-acceptance/projection-check.json) подтвердила изменение только6case/parameter residuals;963остальных case unchanged. Проверки:19literalvariants,23casecontracts,5dimensionseverycase,refs/hashes,6row-onlyproposeddiff и independentreview ACCEPT01–04.
