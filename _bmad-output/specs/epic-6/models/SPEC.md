---
id: SPEC-E6-D
companions:
  - ../rules.md
sources: []
---

# Плагины моделей и генерации

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагины управляют каталогом провайдеров, списком моделей, выбором по умолчанию и генерацией. Сопоставлять результат публичного метода с эталоном соответствующего API.

Один запуск охватывает только один выбранный раздел `E6-D…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-D1

**Просмотр и перезагрузка провайдеров**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.provider.get.transform-order` | `6-011` | `/tasks/213` |
| `M5.09.r.provider.get.error` | `6-011` | `/tasks/212` |
| `M5.10.r.provider.get.scope` | `6-012` | `/tasks/213` |
| `M5.10.r.provider.get.finalizer` | `6-012` | `/tasks/212` |
| `M5.09.r.provider.list.transform-order` | `6-011` | `/tasks/215` |
| `M5.09.r.provider.list.error` | `6-011` | `/tasks/214` |
| `M5.10.r.provider.list.scope` | `6-012` | `/tasks/215` |
| `M5.10.r.provider.list.finalizer` | `6-012` | `/tasks/214` |
| `M5.09.r.provider.reload.transform-order` | `6-011` | `/tasks/217` |
| `M5.09.r.provider.reload.error` | `6-011` | `/tasks/216` |
| `M5.10.r.provider.reload.scope` | `6-012` | `/tasks/217` |
| `M5.10.r.provider.reload.finalizer` | `6-012` | `/tasks/216` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D1
```

## E6-D2

**Преобразование каталога и добавление провайдера**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.provider.transform.transform-order` | `6-011` | `/tasks/219` |
| `M5.09.r.provider.transform.error` | `6-011` | `/tasks/218` |
| `M5.10.r.provider.transform.scope` | `6-012` | `/tasks/219` |
| `M5.10.r.provider.transform.finalizer` | `6-012` | `/tasks/218` |
| `M5.09.r.editor.provider.add.transform-order` | `6-011` | `/tasks/79` |
| `M5.09.r.editor.provider.add.error` | `6-011` | `/tasks/78` |
| `M5.10.r.editor.provider.add.scope` | `6-012` | `/tasks/79` |
| `M5.10.r.editor.provider.add.finalizer` | `6-012` | `/tasks/78` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D2
```

## E6-D3

**Чтение провайдеров в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.provider.get.transform-order` | `6-011` | `/tasks/81` |
| `M5.09.r.editor.provider.get.error` | `6-011` | `/tasks/80` |
| `M5.10.r.editor.provider.get.scope` | `6-012` | `/tasks/81` |
| `M5.10.r.editor.provider.get.finalizer` | `6-012` | `/tasks/80` |
| `M5.09.r.editor.provider.list.transform-order` | `6-011` | `/tasks/83` |
| `M5.09.r.editor.provider.list.error` | `6-011` | `/tasks/82` |
| `M5.10.r.editor.provider.list.scope` | `6-012` | `/tasks/83` |
| `M5.10.r.editor.provider.list.finalizer` | `6-012` | `/tasks/82` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D3
```

## E6-D4

**Изменение и удаление провайдера**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.provider.update.transform-order` | `6-011` | `/tasks/93` |
| `M5.09.r.editor.provider.update.error` | `6-011` | `/tasks/92` |
| `M5.10.r.editor.provider.update.scope` | `6-012` | `/tasks/93` |
| `M5.10.r.editor.provider.update.finalizer` | `6-012` | `/tasks/92` |
| `M5.09.r.editor.provider.remove.transform-order` | `6-011` | `/tasks/91` |
| `M5.09.r.editor.provider.remove.error` | `6-011` | `/tasks/90` |
| `M5.10.r.editor.provider.remove.scope` | `6-012` | `/tasks/91` |
| `M5.10.r.editor.provider.remove.finalizer` | `6-012` | `/tasks/90` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D4
```

## E6-D5

**Изменение списка моделей провайдера**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.provider.models.set.transform-order` | `6-011` | `/tasks/87` |
| `M5.09.r.editor.provider.models.set.error` | `6-011` | `/tasks/86` |
| `M5.10.r.editor.provider.models.set.scope` | `6-012` | `/tasks/87` |
| `M5.10.r.editor.provider.models.set.finalizer` | `6-012` | `/tasks/86` |
| `M5.09.r.editor.provider.models.update.transform-order` | `6-011` | `/tasks/89` |
| `M5.09.r.editor.provider.models.update.error` | `6-011` | `/tasks/88` |
| `M5.10.r.editor.provider.models.update.scope` | `6-012` | `/tasks/89` |
| `M5.10.r.editor.provider.models.update.finalizer` | `6-012` | `/tasks/88` |
| `M5.09.r.editor.provider.models.remove.transform-order` | `6-011` | `/tasks/85` |
| `M5.09.r.editor.provider.models.remove.error` | `6-011` | `/tasks/84` |
| `M5.10.r.editor.provider.models.remove.scope` | `6-012` | `/tasks/85` |
| `M5.10.r.editor.provider.models.remove.finalizer` | `6-012` | `/tasks/84` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D5
```

## E6-D6

**Список, перезагрузка и выбор модели**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.model.list.transform-order` | `6-011` | `/tasks/195` |
| `M5.09.r.model.list.error` | `6-011` | `/tasks/194` |
| `M5.10.r.model.list.scope` | `6-012` | `/tasks/195` |
| `M5.10.r.model.list.finalizer` | `6-012` | `/tasks/194` |
| `M5.09.r.model.reload.transform-order` | `6-011` | `/tasks/197` |
| `M5.09.r.model.reload.error` | `6-011` | `/tasks/196` |
| `M5.10.r.model.reload.scope` | `6-012` | `/tasks/197` |
| `M5.10.r.model.reload.finalizer` | `6-012` | `/tasks/196` |
| `M5.09.r.model.default.transform-order` | `6-011` | `/tasks/193` |
| `M5.09.r.model.default.error` | `6-011` | `/tasks/192` |
| `M5.10.r.model.default.scope` | `6-012` | `/tasks/193` |
| `M5.10.r.model.default.finalizer` | `6-012` | `/tasks/192` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D6
```

## E6-D7

**Преобразование и чтение моделей**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.model.transform.transform-order` | `6-011` | `/tasks/199` |
| `M5.09.r.model.transform.error` | `6-011` | `/tasks/198` |
| `M5.10.r.model.transform.scope` | `6-012` | `/tasks/199` |
| `M5.10.r.model.transform.finalizer` | `6-012` | `/tasks/198` |
| `M5.09.r.editor.model.get.transform-order` | `6-011` | `/tasks/67` |
| `M5.09.r.editor.model.get.error` | `6-011` | `/tasks/66` |
| `M5.10.r.editor.model.get.scope` | `6-012` | `/tasks/67` |
| `M5.10.r.editor.model.get.finalizer` | `6-012` | `/tasks/66` |
| `M5.09.r.editor.model.list.transform-order` | `6-011` | `/tasks/69` |
| `M5.09.r.editor.model.list.error` | `6-011` | `/tasks/68` |
| `M5.10.r.editor.model.list.scope` | `6-012` | `/tasks/69` |
| `M5.10.r.editor.model.list.finalizer` | `6-012` | `/tasks/68` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D7
```

## E6-D8

**Провайдеры модели в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.model.provider.get.transform-order` | `6-011` | `/tasks/71` |
| `M5.09.r.editor.model.provider.get.error` | `6-011` | `/tasks/70` |
| `M5.10.r.editor.model.provider.get.scope` | `6-012` | `/tasks/71` |
| `M5.10.r.editor.model.provider.get.finalizer` | `6-012` | `/tasks/70` |
| `M5.09.r.editor.model.provider.list.transform-order` | `6-011` | `/tasks/73` |
| `M5.09.r.editor.model.provider.list.error` | `6-011` | `/tasks/72` |
| `M5.10.r.editor.model.provider.list.scope` | `6-012` | `/tasks/73` |
| `M5.10.r.editor.model.provider.list.finalizer` | `6-012` | `/tasks/72` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D8
```

## E6-D9

**Выбор модели по умолчанию в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.model.default.get.transform-order` | `6-011` | `/tasks/63` |
| `M5.09.r.editor.model.default.get.error` | `6-011` | `/tasks/62` |
| `M5.10.r.editor.model.default.get.scope` | `6-012` | `/tasks/63` |
| `M5.10.r.editor.model.default.get.finalizer` | `6-012` | `/tasks/62` |
| `M5.09.r.editor.model.default.set.transform-order` | `6-011` | `/tasks/65` |
| `M5.09.r.editor.model.default.set.error` | `6-011` | `/tasks/64` |
| `M5.10.r.editor.model.default.set.scope` | `6-012` | `/tasks/65` |
| `M5.10.r.editor.model.default.set.finalizer` | `6-012` | `/tasks/64` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D9
```

## E6-D10

**Изменение и удаление модели**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.model.update.transform-order` | `6-011` | `/tasks/77` |
| `M5.09.r.editor.model.update.error` | `6-011` | `/tasks/76` |
| `M5.10.r.editor.model.update.scope` | `6-012` | `/tasks/77` |
| `M5.10.r.editor.model.update.finalizer` | `6-012` | `/tasks/76` |
| `M5.09.r.editor.model.remove.transform-order` | `6-011` | `/tasks/75` |
| `M5.09.r.editor.model.remove.error` | `6-011` | `/tasks/74` |
| `M5.10.r.editor.model.remove.scope` | `6-012` | `/tasks/75` |
| `M5.10.r.editor.model.remove.finalizer` | `6-012` | `/tasks/74` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D10
```

## E6-D11

**Обработчик AI SDK и генерация текста**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.aisdk.hook.transform-order` | `6-011` | `/tasks/9` |
| `M5.09.r.aisdk.hook.error` | `6-011` | `/tasks/8` |
| `M5.10.r.aisdk.hook.scope` | `6-012` | `/tasks/9` |
| `M5.10.r.aisdk.hook.finalizer` | `6-012` | `/tasks/8` |
| `M5.09.r.generate.text.transform-order` | `6-011` | `/tasks/153` |
| `M5.09.r.generate.text.error` | `6-011` | `/tasks/152` |
| `M5.10.r.generate.text.scope` | `6-012` | `/tasks/153` |
| `M5.10.r.generate.text.finalizer` | `6-012` | `/tasks/152` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D11
```

## E6-D12

**Экспериментальная генерация текста, изображений и решений**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.experimental.generate.text.transform-order` | `6-011` | `/tasks/149` |
| `M5.09.r.experimental.generate.text.error` | `6-011` | `/tasks/148` |
| `M5.10.r.experimental.generate.text.scope` | `6-012` | `/tasks/149` |
| `M5.10.r.experimental.generate.text.finalizer` | `6-012` | `/tasks/148` |
| `M5.09.r.experimental.generate.image.transform-order` | `6-011` | `/tasks/147` |
| `M5.09.r.experimental.generate.image.error` | `6-011` | `/tasks/146` |
| `M5.10.r.experimental.generate.image.scope` | `6-012` | `/tasks/147` |
| `M5.10.r.experimental.generate.image.finalizer` | `6-012` | `/tasks/146` |
| `M5.09.r.experimental.generate.decisions.transform-order` | `6-011` | `/tasks/145` |
| `M5.09.r.experimental.generate.decisions.error` | `6-011` | `/tasks/144` |
| `M5.10.r.experimental.generate.decisions.scope` | `6-012` | `/tasks/145` |
| `M5.10.r.experimental.generate.decisions.finalizer` | `6-012` | `/tasks/144` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/models story_id E6-D12
```
