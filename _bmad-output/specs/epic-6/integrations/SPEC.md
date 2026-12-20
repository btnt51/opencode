---
id: SPEC-E6-I
companions:
  - ../rules.md
sources: []
---

# Интеграции и подключение аккаунтов

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Плагин управляет методами подключения, видит состояние авторизации и может корректно завершить или отменить подключение. Для проверок использовать только изолированные тестовые аккаунты.

Один запуск охватывает только один выбранный раздел `E6-I…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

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

## E6-I1

**Просмотр и перезагрузка интеграций**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.get.transform-order` | `6-011` | `/tasks/171` |
| `M5.09.r.integration.get.error` | `6-011` | `/tasks/170` |
| `M5.10.r.integration.get.scope` | `6-012` | `/tasks/171` |
| `M5.10.r.integration.get.finalizer` | `6-012` | `/tasks/170` |
| `M5.09.r.integration.list.transform-order` | `6-011` | `/tasks/173` |
| `M5.09.r.integration.list.error` | `6-011` | `/tasks/172` |
| `M5.10.r.integration.list.scope` | `6-012` | `/tasks/173` |
| `M5.10.r.integration.list.finalizer` | `6-012` | `/tasks/172` |
| `M5.09.r.integration.reload.transform-order` | `6-011` | `/tasks/183` |
| `M5.09.r.integration.reload.error` | `6-011` | `/tasks/182` |
| `M5.10.r.integration.reload.scope` | `6-012` | `/tasks/183` |
| `M5.10.r.integration.reload.finalizer` | `6-012` | `/tasks/182` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I1
```

## E6-I2

**Преобразование и чтение интеграций в редакторе**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.transform.transform-order` | `6-011` | `/tasks/185` |
| `M5.09.r.integration.transform.error` | `6-011` | `/tasks/184` |
| `M5.10.r.integration.transform.scope` | `6-012` | `/tasks/185` |
| `M5.10.r.integration.transform.finalizer` | `6-012` | `/tasks/184` |
| `M5.09.r.editor.integration.get.transform-order` | `6-011` | `/tasks/39` |
| `M5.09.r.editor.integration.get.error` | `6-011` | `/tasks/38` |
| `M5.10.r.editor.integration.get.scope` | `6-012` | `/tasks/39` |
| `M5.10.r.editor.integration.get.finalizer` | `6-012` | `/tasks/38` |
| `M5.09.r.editor.integration.list.transform-order` | `6-011` | `/tasks/41` |
| `M5.09.r.editor.integration.list.error` | `6-011` | `/tasks/40` |
| `M5.10.r.editor.integration.list.scope` | `6-012` | `/tasks/41` |
| `M5.10.r.editor.integration.list.finalizer` | `6-012` | `/tasks/40` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I2
```

## E6-I3

**Изменение и удаление интеграций**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.integration.update.transform-order` | `6-011` | `/tasks/51` |
| `M5.09.r.editor.integration.update.error` | `6-011` | `/tasks/50` |
| `M5.10.r.editor.integration.update.scope` | `6-012` | `/tasks/51` |
| `M5.10.r.editor.integration.update.finalizer` | `6-012` | `/tasks/50` |
| `M5.09.r.editor.integration.remove.transform-order` | `6-011` | `/tasks/49` |
| `M5.09.r.editor.integration.remove.error` | `6-011` | `/tasks/48` |
| `M5.10.r.editor.integration.remove.scope` | `6-012` | `/tasks/49` |
| `M5.10.r.editor.integration.remove.finalizer` | `6-012` | `/tasks/48` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I3
```

## E6-I4

**Список и изменение методов подключения**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.editor.integration.method.list.transform-order` | `6-011` | `/tasks/43` |
| `M5.09.r.editor.integration.method.list.error` | `6-011` | `/tasks/42` |
| `M5.10.r.editor.integration.method.list.scope` | `6-012` | `/tasks/43` |
| `M5.10.r.editor.integration.method.list.finalizer` | `6-012` | `/tasks/42` |
| `M5.09.r.editor.integration.method.update.transform-order` | `6-011` | `/tasks/47` |
| `M5.09.r.editor.integration.method.update.error` | `6-011` | `/tasks/46` |
| `M5.10.r.editor.integration.method.update.scope` | `6-012` | `/tasks/47` |
| `M5.10.r.editor.integration.method.update.finalizer` | `6-012` | `/tasks/46` |
| `M5.09.r.editor.integration.method.remove.transform-order` | `6-011` | `/tasks/45` |
| `M5.09.r.editor.integration.method.remove.error` | `6-011` | `/tasks/44` |
| `M5.10.r.editor.integration.method.remove.scope` | `6-012` | `/tasks/45` |
| `M5.10.r.editor.integration.method.remove.finalizer` | `6-012` | `/tasks/44` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I4
```

## E6-I5

**Подключение по ключу, внешнее подключение и активация**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.connect.key.transform-order` | `6-011` | `/tasks/163` |
| `M5.09.r.integration.connect.key.error` | `6-011` | `/tasks/162` |
| `M5.10.r.integration.connect.key.scope` | `6-012` | `/tasks/163` |
| `M5.10.r.integration.connect.key.finalizer` | `6-012` | `/tasks/162` |
| `M5.09.r.integration.connect.external.transform-order` | `6-011` | `/tasks/161` |
| `M5.09.r.integration.connect.external.error` | `6-011` | `/tasks/160` |
| `M5.10.r.integration.connect.external.scope` | `6-012` | `/tasks/161` |
| `M5.10.r.integration.connect.external.finalizer` | `6-012` | `/tasks/160` |
| `M5.09.r.credential.activate.transform-order` | `6-011` | `/tasks/17` |
| `M5.09.r.credential.activate.error` | `6-011` | `/tasks/16` |
| `M5.10.r.credential.activate.scope` | `6-012` | `/tasks/17` |
| `M5.10.r.credential.activate.finalizer` | `6-012` | `/tasks/16` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I5
```

## E6-I6

**Активное подключение, состояние и разрешение данных**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.connection.active.transform-order` | `6-011` | `/tasks/165` |
| `M5.09.r.integration.connection.active.error` | `6-011` | `/tasks/164` |
| `M5.10.r.integration.connection.active.scope` | `6-012` | `/tasks/165` |
| `M5.10.r.integration.connection.active.finalizer` | `6-012` | `/tasks/164` |
| `M5.09.r.integration.connection.status.transform-order` | `6-011` | `/tasks/169` |
| `M5.09.r.integration.connection.status.error` | `6-011` | `/tasks/168` |
| `M5.10.r.integration.connection.status.scope` | `6-012` | `/tasks/169` |
| `M5.10.r.integration.connection.status.finalizer` | `6-012` | `/tasks/168` |
| `M5.09.r.integration.connection.resolve.transform-order` | `6-011` | `/tasks/167` |
| `M5.09.r.integration.connection.resolve.error` | `6-011` | `/tasks/166` |
| `M5.10.r.integration.connection.resolve.scope` | `6-012` | `/tasks/167` |
| `M5.10.r.integration.connection.resolve.finalizer` | `6-012` | `/tasks/166` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I6
```

## E6-I7

**Подключение через команду и отмена**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.command.connect.transform-order` | `6-011` | `/tasks/157` |
| `M5.09.r.integration.command.connect.error` | `6-011` | `/tasks/156` |
| `M5.10.r.integration.command.connect.scope` | `6-012` | `/tasks/157` |
| `M5.10.r.integration.command.connect.finalizer` | `6-012` | `/tasks/156` |
| `M5.09.r.integration.command.status.transform-order` | `6-011` | `/tasks/159` |
| `M5.09.r.integration.command.status.error` | `6-011` | `/tasks/158` |
| `M5.10.r.integration.command.status.scope` | `6-012` | `/tasks/159` |
| `M5.10.r.integration.command.status.finalizer` | `6-012` | `/tasks/158` |
| `M5.09.r.integration.command.cancel.transform-order` | `6-011` | `/tasks/155` |
| `M5.09.r.integration.command.cancel.error` | `6-011` | `/tasks/154` |
| `M5.10.r.integration.command.cancel.scope` | `6-012` | `/tasks/155` |
| `M5.10.r.integration.command.cancel.finalizer` | `6-012` | `/tasks/154` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I7
```

## E6-I8

**Начало и состояние OAuth**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.oauth.connect.transform-order` | `6-011` | `/tasks/179` |
| `M5.09.r.integration.oauth.connect.error` | `6-011` | `/tasks/178` |
| `M5.10.r.integration.oauth.connect.scope` | `6-012` | `/tasks/179` |
| `M5.10.r.integration.oauth.connect.finalizer` | `6-012` | `/tasks/178` |
| `M5.09.r.integration.oauth.status.transform-order` | `6-011` | `/tasks/181` |
| `M5.09.r.integration.oauth.status.error` | `6-011` | `/tasks/180` |
| `M5.10.r.integration.oauth.status.scope` | `6-012` | `/tasks/181` |
| `M5.10.r.integration.oauth.status.finalizer` | `6-012` | `/tasks/180` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I8
```

## E6-I9

**Завершение и отмена OAuth**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.09.r.integration.oauth.complete.transform-order` | `6-011` | `/tasks/177` |
| `M5.09.r.integration.oauth.complete.error` | `6-011` | `/tasks/176` |
| `M5.10.r.integration.oauth.complete.scope` | `6-012` | `/tasks/177` |
| `M5.10.r.integration.oauth.complete.finalizer` | `6-012` | `/tasks/176` |
| `M5.09.r.integration.oauth.cancel.transform-order` | `6-011` | `/tasks/175` |
| `M5.09.r.integration.oauth.cancel.error` | `6-011` | `/tasks/174` |
| `M5.10.r.integration.oauth.cancel.scope` | `6-012` | `/tasks/175` |
| `M5.10.r.integration.oauth.cancel.finalizer` | `6-012` | `/tasks/174` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/integrations story_id E6-I9
```
