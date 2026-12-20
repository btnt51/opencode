---
id: SPEC-E6-R
companions:
  - ../rules.md
sources: []
---

# Поиск и справочные данные в API плагинов

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин управляет источниками и веб-поиском через оба API. В разделе расширений отдельно проверяются сквозные операции и их ограничения.

Один запуск охватывает только один выбранный раздел `E6-R…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-R1

**Список и преобразование справочных источников**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.reference.list.transform-order` | `6-011` | `/tasks/221` |
| `M5.09.r.reference.list.error` | `6-011` | `/tasks/220` |
| `M5.10.r.reference.list.scope` | `6-012` | `/tasks/221` |
| `M5.10.r.reference.list.finalizer` | `6-012` | `/tasks/220` |
| `M5.09.r.reference.reload.transform-order` | `6-011` | `/tasks/223` |
| `M5.09.r.reference.reload.error` | `6-011` | `/tasks/222` |
| `M5.10.r.reference.reload.scope` | `6-012` | `/tasks/223` |
| `M5.10.r.reference.reload.finalizer` | `6-012` | `/tasks/222` |
| `M5.09.r.reference.transform.transform-order` | `6-011` | `/tasks/225` |
| `M5.09.r.reference.transform.error` | `6-011` | `/tasks/224` |
| `M5.10.r.reference.transform.scope` | `6-012` | `/tasks/225` |
| `M5.10.r.reference.transform.finalizer` | `6-012` | `/tasks/224` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R1
```

## E6-R2

**Чтение справочных источников в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.reference.get.transform-order` | `6-011` | `/tasks/97` |
| `M5.09.r.editor.reference.get.error` | `6-011` | `/tasks/96` |
| `M5.10.r.editor.reference.get.scope` | `6-012` | `/tasks/97` |
| `M5.10.r.editor.reference.get.finalizer` | `6-012` | `/tasks/96` |
| `M5.09.r.editor.reference.list.transform-order` | `6-011` | `/tasks/99` |
| `M5.09.r.editor.reference.list.error` | `6-011` | `/tasks/98` |
| `M5.10.r.editor.reference.list.scope` | `6-012` | `/tasks/99` |
| `M5.10.r.editor.reference.list.finalizer` | `6-012` | `/tasks/98` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R2
```

## E6-R3

**Добавление и удаление справочных источников**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.reference.add.transform-order` | `6-011` | `/tasks/95` |
| `M5.09.r.editor.reference.add.error` | `6-011` | `/tasks/94` |
| `M5.10.r.editor.reference.add.scope` | `6-012` | `/tasks/95` |
| `M5.10.r.editor.reference.add.finalizer` | `6-012` | `/tasks/94` |
| `M5.09.r.editor.reference.remove.transform-order` | `6-011` | `/tasks/101` |
| `M5.09.r.editor.reference.remove.error` | `6-011` | `/tasks/100` |
| `M5.10.r.editor.reference.remove.scope` | `6-012` | `/tasks/101` |
| `M5.10.r.editor.reference.remove.finalizer` | `6-012` | `/tasks/100` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R3
```

## E6-R4

**Провайдеры веб-поиска и запрос**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.websearch.providers.transform-order` | `6-011` | `/tasks/309` |
| `M5.09.r.websearch.providers.error` | `6-011` | `/tasks/308` |
| `M5.10.r.websearch.providers.scope` | `6-012` | `/tasks/309` |
| `M5.10.r.websearch.providers.finalizer` | `6-012` | `/tasks/308` |
| `M5.09.r.websearch.query.transform-order` | `6-011` | `/tasks/311` |
| `M5.09.r.websearch.query.error` | `6-011` | `/tasks/310` |
| `M5.10.r.websearch.query.scope` | `6-012` | `/tasks/311` |
| `M5.10.r.websearch.query.finalizer` | `6-012` | `/tasks/310` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R4
```

## E6-R5

**Перезагрузка и преобразование веб-поиска**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.websearch.reload.transform-order` | `6-011` | `/tasks/313` |
| `M5.09.r.websearch.reload.error` | `6-011` | `/tasks/312` |
| `M5.10.r.websearch.reload.scope` | `6-012` | `/tasks/313` |
| `M5.10.r.websearch.reload.finalizer` | `6-012` | `/tasks/312` |
| `M5.09.r.websearch.transform.transform-order` | `6-011` | `/tasks/315` |
| `M5.09.r.websearch.transform.error` | `6-011` | `/tasks/314` |
| `M5.10.r.websearch.transform.scope` | `6-012` | `/tasks/315` |
| `M5.10.r.websearch.transform.finalizer` | `6-012` | `/tasks/314` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R5
```

## E6-R6

**Добавление и выбор поискового провайдера**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.websearch.add.transform-order` | `6-011` | `/tasks/131` |
| `M5.09.r.editor.websearch.add.error` | `6-011` | `/tasks/130` |
| `M5.10.r.editor.websearch.add.scope` | `6-012` | `/tasks/131` |
| `M5.10.r.editor.websearch.add.finalizer` | `6-012` | `/tasks/130` |
| `M5.09.r.editor.websearch.default.get.transform-order` | `6-011` | `/tasks/133` |
| `M5.09.r.editor.websearch.default.get.error` | `6-011` | `/tasks/132` |
| `M5.10.r.editor.websearch.default.get.scope` | `6-012` | `/tasks/133` |
| `M5.10.r.editor.websearch.default.get.finalizer` | `6-012` | `/tasks/132` |
| `M5.09.r.editor.websearch.default.set.transform-order` | `6-011` | `/tasks/135` |
| `M5.09.r.editor.websearch.default.set.error` | `6-011` | `/tasks/134` |
| `M5.10.r.editor.websearch.default.set.scope` | `6-012` | `/tasks/135` |
| `M5.10.r.editor.websearch.default.set.finalizer` | `6-012` | `/tasks/134` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/discovery story_id E6-R6
```
