---
id: SPEC-E6-W
companions:
  - ../rules.md
sources: []
---

# Репозитории, рабочие деревья и артефакты

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин получает состояние репозитория и управляет рабочими деревьями и артефактами. Для изменяющих операций проверять границы проекта и очистку на временных данных.

Один запуск охватывает только один выбранный раздел `E6-W…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-W1

**Состояние и изменения репозитория**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.vcs.get.transform-order` | `6-011` | `/tasks/301` |
| `M5.09.r.vcs.get.error` | `6-011` | `/tasks/300` |
| `M5.10.r.vcs.get.scope` | `6-012` | `/tasks/301` |
| `M5.10.r.vcs.get.finalizer` | `6-012` | `/tasks/300` |
| `M5.09.r.vcs.status.transform-order` | `6-011` | `/tasks/305` |
| `M5.09.r.vcs.status.error` | `6-011` | `/tasks/304` |
| `M5.10.r.vcs.status.scope` | `6-012` | `/tasks/305` |
| `M5.10.r.vcs.status.finalizer` | `6-012` | `/tasks/304` |
| `M5.09.r.vcs.diff.transform-order` | `6-011` | `/tasks/299` |
| `M5.09.r.vcs.diff.error` | `6-011` | `/tasks/298` |
| `M5.10.r.vcs.diff.scope` | `6-012` | `/tasks/299` |
| `M5.10.r.vcs.diff.finalizer` | `6-012` | `/tasks/298` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W1
```

## E6-W2

**База сравнения и список веток**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.vcs.base.transform-order` | `6-011` | `/tasks/295` |
| `M5.09.r.vcs.base.error` | `6-011` | `/tasks/294` |
| `M5.10.r.vcs.base.scope` | `6-012` | `/tasks/295` |
| `M5.10.r.vcs.base.finalizer` | `6-012` | `/tasks/294` |
| `M5.09.r.vcs.branch.list.transform-order` | `6-011` | `/tasks/297` |
| `M5.09.r.vcs.branch.list.error` | `6-011` | `/tasks/296` |
| `M5.10.r.vcs.branch.list.scope` | `6-012` | `/tasks/297` |
| `M5.10.r.vcs.branch.list.finalizer` | `6-012` | `/tasks/296` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W2
```

## E6-W3

**Перезагрузка, преобразование и добавление VCS**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.vcs.reload.transform-order` | `6-011` | `/tasks/303` |
| `M5.09.r.vcs.reload.error` | `6-011` | `/tasks/302` |
| `M5.10.r.vcs.reload.scope` | `6-012` | `/tasks/303` |
| `M5.10.r.vcs.reload.finalizer` | `6-012` | `/tasks/302` |
| `M5.09.r.vcs.transform.transform-order` | `6-011` | `/tasks/307` |
| `M5.09.r.vcs.transform.error` | `6-011` | `/tasks/306` |
| `M5.10.r.vcs.transform.scope` | `6-012` | `/tasks/307` |
| `M5.10.r.vcs.transform.finalizer` | `6-012` | `/tasks/306` |
| `M5.09.r.editor.vcs.add.transform-order` | `6-011` | `/tasks/125` |
| `M5.09.r.editor.vcs.add.error` | `6-011` | `/tasks/124` |
| `M5.10.r.editor.vcs.add.scope` | `6-012` | `/tasks/125` |
| `M5.10.r.editor.vcs.add.finalizer` | `6-012` | `/tasks/124` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W3
```

## E6-W4

**Выбор VCS по умолчанию**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.vcs.default.get.transform-order` | `6-011` | `/tasks/127` |
| `M5.09.r.editor.vcs.default.get.error` | `6-011` | `/tasks/126` |
| `M5.10.r.editor.vcs.default.get.scope` | `6-012` | `/tasks/127` |
| `M5.10.r.editor.vcs.default.get.finalizer` | `6-012` | `/tasks/126` |
| `M5.09.r.editor.vcs.default.set.transform-order` | `6-011` | `/tasks/129` |
| `M5.09.r.editor.vcs.default.set.error` | `6-011` | `/tasks/128` |
| `M5.10.r.editor.vcs.default.set.scope` | `6-012` | `/tasks/129` |
| `M5.10.r.editor.vcs.default.set.finalizer` | `6-012` | `/tasks/128` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W4
```

## E6-W5

**Создание, список и удаление рабочих деревьев**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.worktree.create.transform-order` | `6-011` | `/tasks/317` |
| `M5.09.r.worktree.create.error` | `6-011` | `/tasks/316` |
| `M5.10.r.worktree.create.scope` | `6-012` | `/tasks/317` |
| `M5.10.r.worktree.create.finalizer` | `6-012` | `/tasks/316` |
| `M5.09.r.worktree.list.transform-order` | `6-011` | `/tasks/319` |
| `M5.09.r.worktree.list.error` | `6-011` | `/tasks/318` |
| `M5.10.r.worktree.list.scope` | `6-012` | `/tasks/319` |
| `M5.10.r.worktree.list.finalizer` | `6-012` | `/tasks/318` |
| `M5.09.r.worktree.remove.transform-order` | `6-011` | `/tasks/325` |
| `M5.09.r.worktree.remove.error` | `6-011` | `/tasks/324` |
| `M5.10.r.worktree.remove.scope` | `6-012` | `/tasks/325` |
| `M5.10.r.worktree.remove.finalizer` | `6-012` | `/tasks/324` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W5
```

## E6-W6

**Обновление и перезагрузка рабочих деревьев**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.worktree.refresh.transform-order` | `6-011` | `/tasks/321` |
| `M5.09.r.worktree.refresh.error` | `6-011` | `/tasks/320` |
| `M5.10.r.worktree.refresh.scope` | `6-012` | `/tasks/321` |
| `M5.10.r.worktree.refresh.finalizer` | `6-012` | `/tasks/320` |
| `M5.09.r.worktree.reload.transform-order` | `6-011` | `/tasks/323` |
| `M5.09.r.worktree.reload.error` | `6-011` | `/tasks/322` |
| `M5.10.r.worktree.reload.scope` | `6-012` | `/tasks/323` |
| `M5.10.r.worktree.reload.finalizer` | `6-012` | `/tasks/322` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W6
```

## E6-W7

**Преобразование и добавление рабочих деревьев**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.worktree.transform.transform-order` | `6-011` | `/tasks/327` |
| `M5.09.r.worktree.transform.error` | `6-011` | `/tasks/326` |
| `M5.10.r.worktree.transform.scope` | `6-012` | `/tasks/327` |
| `M5.10.r.worktree.transform.finalizer` | `6-012` | `/tasks/326` |
| `M5.09.r.editor.worktree.add.transform-order` | `6-011` | `/tasks/137` |
| `M5.09.r.editor.worktree.add.error` | `6-011` | `/tasks/136` |
| `M5.10.r.editor.worktree.add.scope` | `6-012` | `/tasks/137` |
| `M5.10.r.editor.worktree.add.finalizer` | `6-012` | `/tasks/136` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W7
```

## E6-W8

**Перезагрузка и преобразование артефактов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.experimental.artifact.reload.transform-order` | `6-011` | `/tasks/141` |
| `M5.09.r.experimental.artifact.reload.error` | `6-011` | `/tasks/140` |
| `M5.10.r.experimental.artifact.reload.scope` | `6-012` | `/tasks/141` |
| `M5.10.r.experimental.artifact.reload.finalizer` | `6-012` | `/tasks/140` |
| `M5.09.r.experimental.artifact.transform.transform-order` | `6-011` | `/tasks/143` |
| `M5.09.r.experimental.artifact.transform.error` | `6-011` | `/tasks/142` |
| `M5.10.r.experimental.artifact.transform.scope` | `6-012` | `/tasks/143` |
| `M5.10.r.experimental.artifact.transform.finalizer` | `6-012` | `/tasks/142` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W8
```

## E6-W9

**Добавление и удаление артефактов**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.experimental.artifact.add.transform-order` | `6-011` | `/tasks/31` |
| `M5.09.r.editor.experimental.artifact.add.error` | `6-011` | `/tasks/30` |
| `M5.10.r.editor.experimental.artifact.add.scope` | `6-012` | `/tasks/31` |
| `M5.10.r.editor.experimental.artifact.add.finalizer` | `6-012` | `/tasks/30` |
| `M5.09.r.editor.experimental.artifact.remove.transform-order` | `6-011` | `/tasks/37` |
| `M5.09.r.editor.experimental.artifact.remove.error` | `6-011` | `/tasks/36` |
| `M5.10.r.editor.experimental.artifact.remove.scope` | `6-012` | `/tasks/37` |
| `M5.10.r.editor.experimental.artifact.remove.finalizer` | `6-012` | `/tasks/36` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W9
```

## E6-W10

**Выбор артефакта по умолчанию**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.experimental.artifact.default.get.transform-order` | `6-011` | `/tasks/33` |
| `M5.09.r.editor.experimental.artifact.default.get.error` | `6-011` | `/tasks/32` |
| `M5.10.r.editor.experimental.artifact.default.get.scope` | `6-012` | `/tasks/33` |
| `M5.10.r.editor.experimental.artifact.default.get.finalizer` | `6-012` | `/tasks/32` |
| `M5.09.r.editor.experimental.artifact.default.set.transform-order` | `6-011` | `/tasks/35` |
| `M5.09.r.editor.experimental.artifact.default.set.error` | `6-011` | `/tasks/34` |
| `M5.10.r.editor.experimental.artifact.default.set.scope` | `6-012` | `/tasks/35` |
| `M5.10.r.editor.experimental.artifact.default.set.finalizer` | `6-012` | `/tasks/34` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/projects story_id E6-W10
```
