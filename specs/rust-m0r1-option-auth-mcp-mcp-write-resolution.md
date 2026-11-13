# M0.29.r02.Q-mcp-config — запись MCP-конфигурации

Принято на попытке **1/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/mcp-write-resolution/review1.json). [JSON с доказательствами](rust-m0r1-option-auth-mcp-mcp-write-resolution.json) покрывает13case IDs Q-mcp-config/Q-mcp-empty. Frozen source-map/fixtures не изменяются.

## Контракт

Проверены pinned add.ts/Global, фактический Effect4.0.0-rc.112 и обе поставляемые реализации jsonc-parser3.3.1. Writer меняет только mcp.servers[name]; первые существующие файлы выбираются в порядке opencode.json → opencode.jsonc → .opencode/opencode.json → .opencode/opencode.jsonc. Если файлов нет, используется первый путь. Global=true выбирает global.config; false/negated — cwd.

Empty name присутствует как позиционный аргумент, сохраняется строковым parser и становится ключом `mcp.servers[""]`. Empty operand после `--` даёт `command:[""]` длиной1. Ни один из этих случаев не проверяет пригодность MCP-сервера к запуску; add только сохраняет данные. Без команды и URL возникает mode error до writer.

Принятый MCPADD архив содержит12фактических вызовов: local/env, remote/header,4приоритета путей,global и5ошибок. Снимки подтверждают единственный выбранный изменённый файл для7успешных вызовов, сохранение остальных путей, сохранность прежних JSON-значений в4priority случаях и отсутствие изменений для5ошибок. Выводы для новых литералов — К, подкреплённые связанными Н; точные новые v3captures не заявляются.

| Case ID | Ожидаемое изменение | Связанное наблюдение |
| --- | --- | --- |
| mcp-add-name-empty | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp"} | mcpadd02_remote, mcpadd03_priority_0 |
| mcp-add-command-zero-remote | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp"} | mcpadd02_remote, mcpadd03_priority_0 |
| mcp-add-command-zero | Ошибка до writer | mcpadd05_nameonly |
| mcp-add-command-one | process.cwd(); {"type": "local", "command": ["owned-command"]} | mcpadd01_local, mcpadd03_priority_0 |
| mcp-add-command-many | process.cwd(); {"type": "local", "command": ["owned-command", "-y", "arg"]} | mcpadd01_local, mcpadd03_priority_0 |
| mcp-add-command-empty | process.cwd(); {"type": "local", "command": [""]} | mcpadd01_local, mcpadd03_priority_0 |
| mcp-add-header-single | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp", "headers": {"K": "V"}} | mcpadd02_remote, mcpadd03_priority_0 |
| mcp-add-header-repeated | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp", "headers": {"K": "V", "L": "W"}} | mcpadd02_remote, mcpadd03_priority_0 |
| mcp-add-env-single | process.cwd(); {"type": "local", "command": ["owned-command"], "environment": {"K": "V"}} | mcpadd01_local, mcpadd03_priority_0 |
| mcp-add-env-repeated | process.cwd(); {"type": "local", "command": ["owned-command"], "environment": {"K": "V", "L": "W"}} | mcpadd01_local, mcpadd03_priority_0 |
| mcp-add-global-true | global.config; {"type": "remote", "url": "http://127.0.0.1:49378/mcp"} | mcpadd02_remote, mcpadd04_global |
| mcp-add-global-false | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp"} | mcpadd02_remote, mcpadd03_priority_0 |
| mcp-add-global-negated | process.cwd(); {"type": "remote", "url": "http://127.0.0.1:49378/mcp"} | mcpadd02_remote, mcpadd03_priority_0 |

## Приёмка и границы

После приёмки overlay остаётся25случаев с runtime-вопросами в3группах. Новых Original-запусков0, параметров повышено0,8exactreuse сохранены; M0 остаётся28/65. Существующие observations не объявляются новыми invocation/endpoint/exit/output свидетельствами. Сохранность выбранного файла означает прежние JSON-значения вне изменяемого свойства, а не побайтовое сохранение форматирования.

Проверки:13точныхID, hashes baseline/dependencies/archive/member/fixture bytes, значения actual local/env и remote/header, before/after paths и preservation, итоговое ревью MWRITE01–04. Никакая новая система capture/checker не создавалась.

[Механическая сверка](evidence/rust-m0r1-option-auth-mcp/mcp-write-resolution/mechanical-check1.json) PASS; выполнена проверка сохранённых данных и исходников, не новый runtime.
