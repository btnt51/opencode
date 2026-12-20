---
id: SPEC-E6-A
companions:
  - ../rules.md
sources: []
---

# Агенты, команды и навыки

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин может читать и менять набор агентов, команд и навыков. Для редакторов проверять изменения через соответствующий обработчик преобразования.

Один запуск охватывает только один выбранный раздел `E6-A…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-A1

**Чтение и обновление списка агентов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.agent.get.transform-order` | `6-011` | `/tasks/1` |
| `M5.09.r.agent.get.error` | `6-011` | `/tasks/0` |
| `M5.10.r.agent.get.scope` | `6-012` | `/tasks/1` |
| `M5.10.r.agent.get.finalizer` | `6-012` | `/tasks/0` |
| `M5.09.r.agent.list.transform-order` | `6-011` | `/tasks/3` |
| `M5.09.r.agent.list.error` | `6-011` | `/tasks/2` |
| `M5.10.r.agent.list.scope` | `6-012` | `/tasks/3` |
| `M5.10.r.agent.list.finalizer` | `6-012` | `/tasks/2` |
| `M5.09.r.agent.reload.transform-order` | `6-011` | `/tasks/5` |
| `M5.09.r.agent.reload.error` | `6-011` | `/tasks/4` |
| `M5.10.r.agent.reload.scope` | `6-012` | `/tasks/5` |
| `M5.10.r.agent.reload.finalizer` | `6-012` | `/tasks/4` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A1
```

## E6-A2

**Преобразование агентов и выбор по умолчанию**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.agent.transform.transform-order` | `6-011` | `/tasks/7` |
| `M5.09.r.agent.transform.error` | `6-011` | `/tasks/6` |
| `M5.10.r.agent.transform.scope` | `6-012` | `/tasks/7` |
| `M5.10.r.agent.transform.finalizer` | `6-012` | `/tasks/6` |
| `M5.09.r.editor.agent.default.transform-order` | `6-011` | `/tasks/19` |
| `M5.09.r.editor.agent.default.error` | `6-011` | `/tasks/18` |
| `M5.10.r.editor.agent.default.scope` | `6-012` | `/tasks/19` |
| `M5.10.r.editor.agent.default.finalizer` | `6-012` | `/tasks/18` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A2
```

## E6-A3

**Поиск и список агентов в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.agent.get.transform-order` | `6-011` | `/tasks/21` |
| `M5.09.r.editor.agent.get.error` | `6-011` | `/tasks/20` |
| `M5.10.r.editor.agent.get.scope` | `6-012` | `/tasks/21` |
| `M5.10.r.editor.agent.get.finalizer` | `6-012` | `/tasks/20` |
| `M5.09.r.editor.agent.list.transform-order` | `6-011` | `/tasks/23` |
| `M5.09.r.editor.agent.list.error` | `6-011` | `/tasks/22` |
| `M5.10.r.editor.agent.list.scope` | `6-012` | `/tasks/23` |
| `M5.10.r.editor.agent.list.finalizer` | `6-012` | `/tasks/22` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A3
```

## E6-A4

**Изменение и удаление агента**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.agent.update.transform-order` | `6-011` | `/tasks/27` |
| `M5.09.r.editor.agent.update.error` | `6-011` | `/tasks/26` |
| `M5.10.r.editor.agent.update.scope` | `6-012` | `/tasks/27` |
| `M5.10.r.editor.agent.update.finalizer` | `6-012` | `/tasks/26` |
| `M5.09.r.editor.agent.remove.transform-order` | `6-011` | `/tasks/25` |
| `M5.09.r.editor.agent.remove.error` | `6-011` | `/tasks/24` |
| `M5.10.r.editor.agent.remove.scope` | `6-012` | `/tasks/25` |
| `M5.10.r.editor.agent.remove.finalizer` | `6-012` | `/tasks/24` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A4
```

## E6-A5

**Список и перезагрузка команд**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.command.list.transform-order` | `6-011` | `/tasks/11` |
| `M5.09.r.command.list.error` | `6-011` | `/tasks/10` |
| `M5.10.r.command.list.scope` | `6-012` | `/tasks/11` |
| `M5.10.r.command.list.finalizer` | `6-012` | `/tasks/10` |
| `M5.09.r.command.reload.transform-order` | `6-011` | `/tasks/13` |
| `M5.09.r.command.reload.error` | `6-011` | `/tasks/12` |
| `M5.10.r.command.reload.scope` | `6-012` | `/tasks/13` |
| `M5.10.r.command.reload.finalizer` | `6-012` | `/tasks/12` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A5
```

## E6-A6

**Преобразование и добавление команд**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.command.transform.transform-order` | `6-011` | `/tasks/15` |
| `M5.09.r.command.transform.error` | `6-011` | `/tasks/14` |
| `M5.10.r.command.transform.scope` | `6-012` | `/tasks/15` |
| `M5.10.r.command.transform.finalizer` | `6-012` | `/tasks/14` |
| `M5.09.r.editor.command.add.transform-order` | `6-011` | `/tasks/29` |
| `M5.09.r.editor.command.add.error` | `6-011` | `/tasks/28` |
| `M5.10.r.editor.command.add.scope` | `6-012` | `/tasks/29` |
| `M5.10.r.editor.command.add.finalizer` | `6-012` | `/tasks/28` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A6
```

## E6-A7

**Чтение и преобразование навыков**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.skill.list.transform-order` | `6-011` | `/tasks/273` |
| `M5.09.r.skill.list.error` | `6-011` | `/tasks/272` |
| `M5.10.r.skill.list.scope` | `6-012` | `/tasks/273` |
| `M5.10.r.skill.list.finalizer` | `6-012` | `/tasks/272` |
| `M5.09.r.skill.reload.transform-order` | `6-011` | `/tasks/275` |
| `M5.09.r.skill.reload.error` | `6-011` | `/tasks/274` |
| `M5.10.r.skill.reload.scope` | `6-012` | `/tasks/275` |
| `M5.10.r.skill.reload.finalizer` | `6-012` | `/tasks/274` |
| `M5.09.r.skill.transform.transform-order` | `6-011` | `/tasks/277` |
| `M5.09.r.skill.transform.error` | `6-011` | `/tasks/276` |
| `M5.10.r.skill.transform.scope` | `6-012` | `/tasks/277` |
| `M5.10.r.skill.transform.finalizer` | `6-012` | `/tasks/276` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A7
```

## E6-A8

**Добавление и чтение навыков в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.skill.add.transform-order` | `6-011` | `/tasks/103` |
| `M5.09.r.editor.skill.add.error` | `6-011` | `/tasks/102` |
| `M5.10.r.editor.skill.add.scope` | `6-012` | `/tasks/103` |
| `M5.10.r.editor.skill.add.finalizer` | `6-012` | `/tasks/102` |
| `M5.09.r.editor.skill.get.transform-order` | `6-011` | `/tasks/105` |
| `M5.09.r.editor.skill.get.error` | `6-011` | `/tasks/104` |
| `M5.10.r.editor.skill.get.scope` | `6-012` | `/tasks/105` |
| `M5.10.r.editor.skill.get.finalizer` | `6-012` | `/tasks/104` |
| `M5.09.r.editor.skill.list.transform-order` | `6-011` | `/tasks/107` |
| `M5.09.r.editor.skill.list.error` | `6-011` | `/tasks/106` |
| `M5.10.r.editor.skill.list.scope` | `6-012` | `/tasks/107` |
| `M5.10.r.editor.skill.list.finalizer` | `6-012` | `/tasks/106` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A8
```

## E6-A9

**Изменение и удаление навыков**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.skill.update.transform-order` | `6-011` | `/tasks/111` |
| `M5.09.r.editor.skill.update.error` | `6-011` | `/tasks/110` |
| `M5.10.r.editor.skill.update.scope` | `6-012` | `/tasks/111` |
| `M5.10.r.editor.skill.update.finalizer` | `6-012` | `/tasks/110` |
| `M5.09.r.editor.skill.remove.transform-order` | `6-011` | `/tasks/109` |
| `M5.09.r.editor.skill.remove.error` | `6-011` | `/tasks/108` |
| `M5.10.r.editor.skill.remove.scope` | `6-012` | `/tasks/109` |
| `M5.10.r.editor.skill.remove.finalizer` | `6-012` | `/tasks/108` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/agents story_id E6-A9
```
