---
id: SPEC-E6-C
companions:
  - ../rules.md
sources: []
---

# Сессии и состояние плагинов

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин управляет сессией через публичные операции, наблюдает события и работает с хранилищем. Проверять наблюдаемый порядок, состояние и границы доступа.

Один запуск охватывает только один выбранный раздел `E6-C…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-C1

**Создание и поиск сессии**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.create.transform-order` | `6-011` | `/tasks/237` |
| `M5.09.r.session.create.error` | `6-011` | `/tasks/236` |
| `M5.10.r.session.create.scope` | `6-012` | `/tasks/237` |
| `M5.10.r.session.create.finalizer` | `6-012` | `/tasks/236` |
| `M5.09.r.session.get.transform-order` | `6-011` | `/tasks/241` |
| `M5.09.r.session.get.error` | `6-011` | `/tasks/240` |
| `M5.10.r.session.get.scope` | `6-012` | `/tasks/241` |
| `M5.10.r.session.get.finalizer` | `6-012` | `/tasks/240` |
| `M5.09.r.session.list.transform-order` | `6-011` | `/tasks/253` |
| `M5.09.r.session.list.error` | `6-011` | `/tasks/252` |
| `M5.10.r.session.list.scope` | `6-012` | `/tasks/253` |
| `M5.10.r.session.list.finalizer` | `6-012` | `/tasks/252` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C1
```

## E6-C2

**Обновление, перемещение и удаление сессии**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.update.transform-order` | `6-011` | `/tasks/267` |
| `M5.09.r.session.update.error` | `6-011` | `/tasks/266` |
| `M5.10.r.session.update.scope` | `6-012` | `/tasks/267` |
| `M5.10.r.session.update.finalizer` | `6-012` | `/tasks/266` |
| `M5.09.r.session.move.transform-order` | `6-011` | `/tasks/255` |
| `M5.09.r.session.move.error` | `6-011` | `/tasks/254` |
| `M5.10.r.session.move.scope` | `6-012` | `/tasks/255` |
| `M5.10.r.session.move.finalizer` | `6-012` | `/tasks/254` |
| `M5.09.r.session.remove.transform-order` | `6-011` | `/tasks/259` |
| `M5.09.r.session.remove.error` | `6-011` | `/tasks/258` |
| `M5.10.r.session.remove.scope` | `6-012` | `/tasks/259` |
| `M5.10.r.session.remove.finalizer` | `6-012` | `/tasks/258` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C2
```

## E6-C3

**Пользовательское сообщение, команда и синтетический ввод**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.prompt.transform-order` | `6-011` | `/tasks/257` |
| `M5.09.r.session.prompt.error` | `6-011` | `/tasks/256` |
| `M5.10.r.session.prompt.scope` | `6-012` | `/tasks/257` |
| `M5.10.r.session.prompt.finalizer` | `6-012` | `/tasks/256` |
| `M5.09.r.session.command.transform-order` | `6-011` | `/tasks/231` |
| `M5.09.r.session.command.error` | `6-011` | `/tasks/230` |
| `M5.10.r.session.command.scope` | `6-012` | `/tasks/231` |
| `M5.10.r.session.command.finalizer` | `6-012` | `/tasks/230` |
| `M5.09.r.session.synthetic.transform-order` | `6-011` | `/tasks/265` |
| `M5.09.r.session.synthetic.error` | `6-011` | `/tasks/264` |
| `M5.10.r.session.synthetic.scope` | `6-012` | `/tasks/265` |
| `M5.10.r.session.synthetic.finalizer` | `6-012` | `/tasks/264` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C3
```

## E6-C4

**Генерация, ожидание и прерывание**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.generate.transform-order` | `6-011` | `/tasks/239` |
| `M5.09.r.session.generate.error` | `6-011` | `/tasks/238` |
| `M5.10.r.session.generate.scope` | `6-012` | `/tasks/239` |
| `M5.10.r.session.generate.finalizer` | `6-012` | `/tasks/238` |
| `M5.09.r.session.wait.transform-order` | `6-011` | `/tasks/269` |
| `M5.09.r.session.wait.error` | `6-011` | `/tasks/268` |
| `M5.10.r.session.wait.scope` | `6-012` | `/tasks/269` |
| `M5.10.r.session.wait.finalizer` | `6-012` | `/tasks/268` |
| `M5.09.r.session.interrupt.transform-order` | `6-011` | `/tasks/251` |
| `M5.09.r.session.interrupt.error` | `6-011` | `/tasks/250` |
| `M5.10.r.session.interrupt.scope` | `6-012` | `/tasks/251` |
| `M5.10.r.session.interrupt.finalizer` | `6-012` | `/tasks/250` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C4
```

## E6-C5

**Переключение агента и модели**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.switchAgent.transform-order` | `6-011` | `/tasks/261` |
| `M5.09.r.session.switchAgent.error` | `6-011` | `/tasks/260` |
| `M5.10.r.session.switchAgent.scope` | `6-012` | `/tasks/261` |
| `M5.10.r.session.switchAgent.finalizer` | `6-012` | `/tasks/260` |
| `M5.09.r.session.switchModel.transform-order` | `6-011` | `/tasks/263` |
| `M5.09.r.session.switchModel.error` | `6-011` | `/tasks/262` |
| `M5.10.r.session.switchModel.scope` | `6-012` | `/tasks/263` |
| `M5.10.r.session.switchModel.finalizer` | `6-012` | `/tasks/262` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C5
```

## E6-C6

**Контекст и сжатие истории**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.context.transform-order` | `6-011` | `/tasks/235` |
| `M5.09.r.session.context.error` | `6-011` | `/tasks/234` |
| `M5.10.r.session.context.scope` | `6-012` | `/tasks/235` |
| `M5.10.r.session.context.finalizer` | `6-012` | `/tasks/234` |
| `M5.09.r.session.compact.transform-order` | `6-011` | `/tasks/233` |
| `M5.09.r.session.compact.error` | `6-011` | `/tasks/232` |
| `M5.10.r.session.compact.scope` | `6-012` | `/tasks/233` |
| `M5.10.r.session.compact.finalizer` | `6-012` | `/tasks/232` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C6
```

## E6-C7

**Список и изменение инструкций**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.instructions.entry.list.transform-order` | `6-011` | `/tasks/245` |
| `M5.09.r.session.instructions.entry.list.error` | `6-011` | `/tasks/244` |
| `M5.10.r.session.instructions.entry.list.scope` | `6-012` | `/tasks/245` |
| `M5.10.r.session.instructions.entry.list.finalizer` | `6-012` | `/tasks/244` |
| `M5.09.r.session.instructions.entry.put.transform-order` | `6-011` | `/tasks/247` |
| `M5.09.r.session.instructions.entry.put.error` | `6-011` | `/tasks/246` |
| `M5.10.r.session.instructions.entry.put.scope` | `6-012` | `/tasks/247` |
| `M5.10.r.session.instructions.entry.put.finalizer` | `6-012` | `/tasks/246` |
| `M5.09.r.session.instructions.entry.remove.transform-order` | `6-011` | `/tasks/249` |
| `M5.09.r.session.instructions.entry.remove.error` | `6-011` | `/tasks/248` |
| `M5.10.r.session.instructions.entry.remove.scope` | `6-012` | `/tasks/249` |
| `M5.10.r.session.instructions.entry.remove.finalizer` | `6-012` | `/tasks/248` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C7
```

## E6-C8

**Обработчик сессии и подписка на события**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.session.hook.transform-order` | `6-011` | `/tasks/243` |
| `M5.09.r.session.hook.error` | `6-011` | `/tasks/242` |
| `M5.10.r.session.hook.scope` | `6-012` | `/tasks/243` |
| `M5.10.r.session.hook.finalizer` | `6-012` | `/tasks/242` |
| `M5.09.r.event.subscribe.transform-order` | `6-011` | `/tasks/139` |
| `M5.09.r.event.subscribe.error` | `6-011` | `/tasks/138` |
| `M5.10.r.event.subscribe.scope` | `6-012` | `/tasks/139` |
| `M5.10.r.event.subscribe.finalizer` | `6-012` | `/tasks/138` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C8
```

## E6-C9

**Запись и чтение данных плагина**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.storage.set.transform-order` | `6-011` | `/tasks/285` |
| `M5.09.r.storage.set.error` | `6-011` | `/tasks/284` |
| `M5.10.r.storage.set.scope` | `6-012` | `/tasks/285` |
| `M5.10.r.storage.set.finalizer` | `6-012` | `/tasks/284` |
| `M5.09.r.storage.get.transform-order` | `6-011` | `/tasks/279` |
| `M5.09.r.storage.get.error` | `6-011` | `/tasks/278` |
| `M5.10.r.storage.get.scope` | `6-012` | `/tasks/279` |
| `M5.10.r.storage.get.finalizer` | `6-012` | `/tasks/278` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C9
```

## E6-C10

**Перебор и удаление данных плагина**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.storage.scan.transform-order` | `6-011` | `/tasks/283` |
| `M5.09.r.storage.scan.error` | `6-011` | `/tasks/282` |
| `M5.10.r.storage.scan.scope` | `6-012` | `/tasks/283` |
| `M5.10.r.storage.scan.finalizer` | `6-012` | `/tasks/282` |
| `M5.09.r.storage.remove.transform-order` | `6-011` | `/tasks/281` |
| `M5.09.r.storage.remove.error` | `6-011` | `/tasks/280` |
| `M5.10.r.storage.remove.scope` | `6-012` | `/tasks/281` |
| `M5.10.r.storage.remove.finalizer` | `6-012` | `/tasks/280` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C10
```

## E6-C11

**Список плагинов и регистрация RPC**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.plugin.list.transform-order` | `6-011` | `/tasks/211` |
| `M5.09.r.plugin.list.error` | `6-011` | `/tasks/210` |
| `M5.10.r.plugin.list.scope` | `6-012` | `/tasks/211` |
| `M5.10.r.plugin.list.finalizer` | `6-012` | `/tasks/210` |
| `M5.09.r.rpc.register.transform-order` | `6-011` | `/tasks/229` |
| `M5.09.r.rpc.register.error` | `6-011` | `/tasks/228` |
| `M5.10.r.rpc.register.scope` | `6-012` | `/tasks/229` |
| `M5.10.r.rpc.register.finalizer` | `6-012` | `/tasks/228` |
| `M5.09.r.rpc.$call.transform-order` | `6-011` | `/tasks/227` |
| `M5.09.r.rpc.$call.error` | `6-011` | `/tasks/226` |
| `M5.10.r.rpc.$call.scope` | `6-012` | `/tasks/227` |
| `M5.10.r.rpc.$call.finalizer` | `6-012` | `/tasks/226` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sessions story_id E6-C11
```
