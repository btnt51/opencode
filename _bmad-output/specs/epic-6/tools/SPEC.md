---
id: SPEC-E6-T
companions:
  - ../rules.md
sources: []
---

# Инструменты, разрешения и MCP

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин регистрирует инструменты и серверы MCP, применяет разрешения и обрабатывает запросы. Проверять отказ без побочных эффектов и освобождение ресурсов по M4.

Один запуск охватывает только один выбранный раздел `E6-T…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**Promise** · [Перечень 6-011](../../../../specs/evidence/rust-m5/6-011/manifest.json.gz) · [Акт M5.09.r000](../../../../specs/evidence/rust-m5/6-011/attempt-02.json) · Эталон M0.53

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `transform-order` | M5.09.r000 | Сверить значения и порядок вызовов неизменённого плагина. |
| `error` | M5.09.r000 | Проверить исходную ошибку и очистку после сбоя. |

**Effect** · [Перечень 6-012](../../../../specs/evidence/rust-m5/6-012/manifest.json.gz) · [Акт M5.10.r000](../../../../specs/evidence/rust-m5/6-012/attempt-03.json) · Эталон M0.53

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `scope` | M5.10.r000 | Сверить результат и закрытие области действия согласно эталону. |
| `finalizer` | M5.10.r000 | Проверить, требуется ли финализатор при ошибке или прерывании, когда и сколько раз он вызывается. |

Один метод объединяет четыре самостоятельных результата. Сначала проверить Promise, затем Effect. Для методов редактора использовать область действия соответствующего преобразования. Различать контекст и редактор даже при совпадающем имени. Условия завершения и финализации брать из конкретной строки перечня Effect.

## E6-T1

**Список, перезагрузка и преобразование инструментов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.tool.list.transform-order` | `6-011` | `/tasks/289` |
| `M5.09.r.tool.list.error` | `6-011` | `/tasks/288` |
| `M5.10.r.tool.list.scope` | `6-012` | `/tasks/289` |
| `M5.10.r.tool.list.finalizer` | `6-012` | `/tasks/288` |
| `M5.09.r.tool.reload.transform-order` | `6-011` | `/tasks/291` |
| `M5.09.r.tool.reload.error` | `6-011` | `/tasks/290` |
| `M5.10.r.tool.reload.scope` | `6-012` | `/tasks/291` |
| `M5.10.r.tool.reload.finalizer` | `6-012` | `/tasks/290` |
| `M5.09.r.tool.transform.transform-order` | `6-011` | `/tasks/293` |
| `M5.09.r.tool.transform.error` | `6-011` | `/tasks/292` |
| `M5.10.r.tool.transform.scope` | `6-012` | `/tasks/293` |
| `M5.10.r.tool.transform.finalizer` | `6-012` | `/tasks/292` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T1
```

## E6-T2

**Обработчики инструментов, командной оболочки и чтение терминала**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.tool.hook.transform-order` | `6-011` | `/tasks/287` |
| `M5.09.r.tool.hook.error` | `6-011` | `/tasks/286` |
| `M5.10.r.tool.hook.scope` | `6-012` | `/tasks/287` |
| `M5.10.r.tool.hook.finalizer` | `6-012` | `/tasks/286` |
| `M5.09.r.shell.hook.transform-order` | `6-011` | `/tasks/271` |
| `M5.09.r.shell.hook.error` | `6-011` | `/tasks/270` |
| `M5.10.r.shell.hook.scope` | `6-012` | `/tasks/271` |
| `M5.10.r.shell.hook.finalizer` | `6-012` | `/tasks/270` |
| `M5.09.r.experimental.terminal.read.transform-order` | `6-011` | `/tasks/151` |
| `M5.09.r.experimental.terminal.read.error` | `6-011` | `/tasks/150` |
| `M5.10.r.experimental.terminal.read.scope` | `6-012` | `/tasks/151` |
| `M5.10.r.experimental.terminal.read.finalizer` | `6-012` | `/tasks/150` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T2
```

## E6-T3

**Добавление инструмента и пространство имён**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.tool.add.transform-order` | `6-011` | `/tasks/113` |
| `M5.09.r.editor.tool.add.error` | `6-011` | `/tasks/112` |
| `M5.10.r.editor.tool.add.scope` | `6-012` | `/tasks/113` |
| `M5.10.r.editor.tool.add.finalizer` | `6-012` | `/tasks/112` |
| `M5.09.r.editor.tool.namespace.transform-order` | `6-011` | `/tasks/119` |
| `M5.09.r.editor.tool.namespace.error` | `6-011` | `/tasks/118` |
| `M5.10.r.editor.tool.namespace.scope` | `6-012` | `/tasks/119` |
| `M5.10.r.editor.tool.namespace.finalizer` | `6-012` | `/tasks/118` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T3
```

## E6-T4

**Чтение инструментов в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.tool.get.transform-order` | `6-011` | `/tasks/115` |
| `M5.09.r.editor.tool.get.error` | `6-011` | `/tasks/114` |
| `M5.10.r.editor.tool.get.scope` | `6-012` | `/tasks/115` |
| `M5.10.r.editor.tool.get.finalizer` | `6-012` | `/tasks/114` |
| `M5.09.r.editor.tool.list.transform-order` | `6-011` | `/tasks/117` |
| `M5.09.r.editor.tool.list.error` | `6-011` | `/tasks/116` |
| `M5.10.r.editor.tool.list.scope` | `6-012` | `/tasks/117` |
| `M5.10.r.editor.tool.list.finalizer` | `6-012` | `/tasks/116` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T4
```

## E6-T5

**Изменение и удаление инструментов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.tool.update.transform-order` | `6-011` | `/tasks/123` |
| `M5.09.r.editor.tool.update.error` | `6-011` | `/tasks/122` |
| `M5.10.r.editor.tool.update.scope` | `6-012` | `/tasks/123` |
| `M5.10.r.editor.tool.update.finalizer` | `6-012` | `/tasks/122` |
| `M5.09.r.editor.tool.remove.transform-order` | `6-011` | `/tasks/121` |
| `M5.09.r.editor.tool.remove.error` | `6-011` | `/tasks/120` |
| `M5.10.r.editor.tool.remove.scope` | `6-012` | `/tasks/121` |
| `M5.10.r.editor.tool.remove.finalizer` | `6-012` | `/tasks/120` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T5
```

## E6-T6

**Запросы разрешений и ответы**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.permission.list.transform-order` | `6-011` | `/tasks/207` |
| `M5.09.r.permission.list.error` | `6-011` | `/tasks/206` |
| `M5.10.r.permission.list.scope` | `6-012` | `/tasks/207` |
| `M5.10.r.permission.list.finalizer` | `6-012` | `/tasks/206` |
| `M5.09.r.permission.get.transform-order` | `6-011` | `/tasks/203` |
| `M5.09.r.permission.get.error` | `6-011` | `/tasks/202` |
| `M5.10.r.permission.get.scope` | `6-012` | `/tasks/203` |
| `M5.10.r.permission.get.finalizer` | `6-012` | `/tasks/202` |
| `M5.09.r.permission.reply.transform-order` | `6-011` | `/tasks/209` |
| `M5.09.r.permission.reply.error` | `6-011` | `/tasks/208` |
| `M5.10.r.permission.reply.scope` | `6-012` | `/tasks/209` |
| `M5.10.r.permission.reply.finalizer` | `6-012` | `/tasks/208` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T6
```

## E6-T7

**Проверка разрешений и обработчик**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.permission.assert.transform-order` | `6-011` | `/tasks/201` |
| `M5.09.r.permission.assert.error` | `6-011` | `/tasks/200` |
| `M5.10.r.permission.assert.scope` | `6-012` | `/tasks/201` |
| `M5.10.r.permission.assert.finalizer` | `6-012` | `/tasks/200` |
| `M5.09.r.permission.hook.transform-order` | `6-011` | `/tasks/205` |
| `M5.09.r.permission.hook.error` | `6-011` | `/tasks/204` |
| `M5.10.r.permission.hook.scope` | `6-012` | `/tasks/205` |
| `M5.10.r.permission.hook.finalizer` | `6-012` | `/tasks/204` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T7
```

## E6-T8

**Список, перезагрузка и преобразование MCP**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.mcp.list.transform-order` | `6-011` | `/tasks/187` |
| `M5.09.r.mcp.list.error` | `6-011` | `/tasks/186` |
| `M5.10.r.mcp.list.scope` | `6-012` | `/tasks/187` |
| `M5.10.r.mcp.list.finalizer` | `6-012` | `/tasks/186` |
| `M5.09.r.mcp.reload.transform-order` | `6-011` | `/tasks/189` |
| `M5.09.r.mcp.reload.error` | `6-011` | `/tasks/188` |
| `M5.10.r.mcp.reload.scope` | `6-012` | `/tasks/189` |
| `M5.10.r.mcp.reload.finalizer` | `6-012` | `/tasks/188` |
| `M5.09.r.mcp.transform.transform-order` | `6-011` | `/tasks/191` |
| `M5.09.r.mcp.transform.error` | `6-011` | `/tasks/190` |
| `M5.10.r.mcp.transform.scope` | `6-012` | `/tasks/191` |
| `M5.10.r.mcp.transform.finalizer` | `6-012` | `/tasks/190` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T8
```

## E6-T9

**Чтение серверов MCP в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.mcp.get.transform-order` | `6-011` | `/tasks/53` |
| `M5.09.r.editor.mcp.get.error` | `6-011` | `/tasks/52` |
| `M5.10.r.editor.mcp.get.scope` | `6-012` | `/tasks/53` |
| `M5.10.r.editor.mcp.get.finalizer` | `6-012` | `/tasks/52` |
| `M5.09.r.editor.mcp.list.transform-order` | `6-011` | `/tasks/55` |
| `M5.09.r.editor.mcp.list.error` | `6-011` | `/tasks/54` |
| `M5.10.r.editor.mcp.list.scope` | `6-012` | `/tasks/55` |
| `M5.10.r.editor.mcp.list.finalizer` | `6-012` | `/tasks/54` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T9
```

## E6-T10

**Настройка и удаление серверов MCP**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.mcp.set.transform-order` | `6-011` | `/tasks/59` |
| `M5.09.r.editor.mcp.set.error` | `6-011` | `/tasks/58` |
| `M5.10.r.editor.mcp.set.scope` | `6-012` | `/tasks/59` |
| `M5.10.r.editor.mcp.set.finalizer` | `6-012` | `/tasks/58` |
| `M5.09.r.editor.mcp.update.transform-order` | `6-011` | `/tasks/61` |
| `M5.09.r.editor.mcp.update.error` | `6-011` | `/tasks/60` |
| `M5.10.r.editor.mcp.update.scope` | `6-012` | `/tasks/61` |
| `M5.10.r.editor.mcp.update.finalizer` | `6-012` | `/tasks/60` |
| `M5.09.r.editor.mcp.remove.transform-order` | `6-011` | `/tasks/57` |
| `M5.09.r.editor.mcp.remove.error` | `6-011` | `/tasks/56` |
| `M5.10.r.editor.mcp.remove.scope` | `6-012` | `/tasks/57` |
| `M5.10.r.editor.mcp.remove.finalizer` | `6-012` | `/tasks/56` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/tools story_id E6-T10
```
