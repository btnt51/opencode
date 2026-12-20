---
id: SPEC-E6-L
companions:
  - ../rules.md
sources: []
---

# Совместимость со старыми плагинами

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Неизменённые плагины загружаются и получают ожидаемые данные при вызове обработчиков. Сопоставить закреплённые версии, точки входа и применимые наблюдения M0.54. Проверка загрузки сама по себе не подтверждает работу обработчиков.

Один запуск охватывает только один выбранный раздел `E6-L…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**Старые плагины** · [Перечень 6-015](../../../../specs/evidence/rust-m5/6-015/manifest.json.gz) · [Акт M5.14.r000](../../../../specs/evidence/rust-m5/6-015/attempt-02.json) · Эталон M0.54

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `entrypoint` | M5.14.r000 | Загрузить исходный плагин без изменений и проверить точку входа. |
| `hooks-options` | M5.14.r000 | Сверить результат, параметры и порядок вызовов обработчиков. |
| `tools-bunshell` | M5.14.r000, M4 | Сверить вызовы, вывод процесса и фактическую очистку. |
| `auth-sdk` | M5.14.r000 | Сверить вызов, результат и ошибку обратного вызова. |

## E6-L1

**Загрузка плагина, серверная точка входа и TUI**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:entry:Plugin.entrypoint` | `6-015` | `/groups/4` |
| `M5.14.r.legacy-plugin:entry:PluginModule.server.entrypoint` | `6-015` | `/groups/6` |
| `M5.14.r.lane:TUI.entrypoint` | `6-015` | `/groups/1` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L1
```

## E6-L2

**Регистрация и жизненный цикл рабочего пространства**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:entry:PluginInput.experimental_workspace.register.entrypoint` | `6-015` | `/groups/5` |
| `M5.14.r.legacy-plugin:entry:WorkspaceAdapter.configure.entrypoint` | `6-015` | `/groups/7` |
| `M5.14.r.legacy-plugin:entry:WorkspaceAdapter.create.entrypoint` | `6-015` | `/groups/8` |
| `M5.14.r.legacy-plugin:entry:WorkspaceAdapter.target.entrypoint` | `6-015` | `/groups/10` |
| `M5.14.r.legacy-plugin:entry:WorkspaceAdapter.remove.entrypoint` | `6-015` | `/groups/9` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L2
```

## E6-L3

**Параметры, конфигурация, события и завершение**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:option:Config.plugin.hooks-options` | `6-015` | `/groups/32` |
| `M5.14.r.legacy-plugin:option:PluginOptions.hooks-options` | `6-015` | `/groups/33` |
| `M5.14.r.legacy-plugin:hook:config.hooks-options` | `6-015` | `/groups/16` |
| `M5.14.r.legacy-plugin:hook:event.hooks-options` | `6-015` | `/groups/18` |
| `M5.14.r.legacy-plugin:hook:dispose.hooks-options` | `6-015` | `/groups/17` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L3
```

## E6-L4

**Заголовки, сообщения и параметры чата**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:hook:chat.headers.hooks-options` | `6-015` | `/groups/12` |
| `M5.14.r.legacy-plugin:hook:chat.message.hooks-options` | `6-015` | `/groups/13` |
| `M5.14.r.legacy-plugin:hook:chat.params.hooks-options` | `6-015` | `/groups/14` |
| `M5.14.r.legacy-plugin:hook:experimental.chat.messages.transform.hooks-options` | `6-015` | `/groups/19` |
| `M5.14.r.legacy-plugin:hook:experimental.chat.system.transform.hooks-options` | `6-015` | `/groups/20` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L4
```

## E6-L5

**Сжатие контекста, малая модель и завершение текста**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:hook:experimental.session.compacting.hooks-options` | `6-015` | `/groups/23` |
| `M5.14.r.legacy-plugin:hook:experimental.compaction.autocontinue.hooks-options` | `6-015` | `/groups/21` |
| `M5.14.r.legacy-plugin:hook:experimental.provider.small_model.hooks-options` | `6-015` | `/groups/22` |
| `M5.14.r.legacy-plugin:hook:experimental.text.complete.hooks-options` | `6-015` | `/groups/24` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L5
```

## E6-L6

**Команды, окружение, разрешения и обработчики инструментов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:hook:command.execute.before.hooks-options` | `6-015` | `/groups/15` |
| `M5.14.r.legacy-plugin:hook:shell.env.hooks-options` | `6-015` | `/groups/27` |
| `M5.14.r.legacy-plugin:hook:permission.ask.hooks-options` | `6-015` | `/groups/25` |
| `M5.14.r.legacy-plugin:hook:tool.hooks-options` | `6-015` | `/groups/31` |
| `M5.14.r.legacy-plugin:hook:tool.definition.hooks-options` | `6-015` | `/groups/28` |
| `M5.14.r.legacy-plugin:hook:tool.execute.before.hooks-options` | `6-015` | `/groups/30` |
| `M5.14.r.legacy-plugin:hook:tool.execute.after.hooks-options` | `6-015` | `/groups/29` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L6
```

## E6-L7

**Определение инструмента, вызов и BunShell**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.lane:shell.tools-bunshell` | `6-015` | `/groups/3` |
| `M5.14.r.legacy-plugin:tool:tool.tools-bunshell` | `6-015` | `/groups/38` |
| `M5.14.r.legacy-plugin:tool:tool.schema.tools-bunshell` | `6-015` | `/groups/37` |
| `M5.14.r.legacy-plugin:tool:ToolDefinition.execute.tools-bunshell` | `6-015` | `/groups/36` |
| `M5.14.r.legacy-plugin:tool:ToolContext.ask.tools-bunshell` | `6-015` | `/groups/34` |
| `M5.14.r.legacy-plugin:tool:ToolContext.metadata.tools-bunshell` | `6-015` | `/groups/35` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L7
```

## E6-L8

**Авторизация, провайдер и вызовы SDK**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.legacy-plugin:hook:auth.hooks-options` | `6-015` | `/groups/11` |
| `M5.14.r.legacy-plugin:hook:provider.hooks-options` | `6-015` | `/groups/26` |
| `M5.14.r.lane:auth.auth-sdk` | `6-015` | `/groups/2` |
| `M5.14.r.lane:SDK.auth-sdk` | `6-015` | `/groups/0` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L8
```

## E6-L9

**Загрузка неизменённых AFT и Magic Context**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.14.r.package:@cortexkit/aft-opencode@0.66.0.entrypoint` | `6-015` | `/groups/39` |
| `M5.14.r.package:@cortexkit/opencode-magic-context@0.49.68.entrypoint` | `6-015` | `/groups/40` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/legacy story_id E6-L9
```
