---
id: SPEC-E6-X
companions:
  - ../rules.md
sources: []
---

# Расширения поиска, справки и Code Mode

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Клиент, модель и плагин получают согласованные результаты через соответствующую публичную поверхность. Проверить успешный путь, ошибку и запрет по правилам M4 для каждой операции. Учесть все привязки и пробелы в доказательствах M0.55–56.

Один запуск охватывает только один выбранный раздел `E6-X…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**Расширения** · [Перечень 6-022](../../../../specs/evidence/rust-m5/6-022/manifest.json.gz) · [Акт M5.20.r000](../../../../specs/evidence/rust-m5/6-022/attempt-03.json) · Эталон M0.55–56

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `success` | M5.20.r000, M4 | Сверить результат через назначенный публичный интерфейс. |
| `failure-policy` | M5.20.r000, M4 | Сверить ошибки и поведение при запрете операции. |

## E6-X1

**Справочные источники через плагин и HTTP**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.plugin.reference.list.success` | `6-022` | `/groups/33` |
| `M5.20.r.plugin.reference.list.failure-policy` | `6-022` | `/groups/32` |
| `M5.20.r.plugin.reference.reload.success` | `6-022` | `/groups/35` |
| `M5.20.r.plugin.reference.reload.failure-policy` | `6-022` | `/groups/34` |
| `M5.20.r.plugin.reference.transform.success` | `6-022` | `/groups/37` |
| `M5.20.r.plugin.reference.transform.failure-policy` | `6-022` | `/groups/36` |
| `M5.20.r.http.reference.list.success` | `6-022` | `/groups/25` |
| `M5.20.r.http.reference.list.failure-policy` | `6-022` | `/groups/24` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X1
```

## E6-X2

**Редактирование справочных источников**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.editor.reference.add.success` | `6-022` | `/groups/11` |
| `M5.20.r.editor.reference.add.failure-policy` | `6-022` | `/groups/10` |
| `M5.20.r.editor.reference.get.success` | `6-022` | `/groups/13` |
| `M5.20.r.editor.reference.get.failure-policy` | `6-022` | `/groups/12` |
| `M5.20.r.editor.reference.list.success` | `6-022` | `/groups/15` |
| `M5.20.r.editor.reference.list.failure-policy` | `6-022` | `/groups/14` |
| `M5.20.r.editor.reference.remove.success` | `6-022` | `/groups/17` |
| `M5.20.r.editor.reference.remove.failure-policy` | `6-022` | `/groups/16` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X2
```

## E6-X3

**Провайдеры веб-поиска и преобразование списка**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.plugin.websearch.providers.success` | `6-022` | `/groups/39` |
| `M5.20.r.plugin.websearch.providers.failure-policy` | `6-022` | `/groups/38` |
| `M5.20.r.plugin.websearch.reload.success` | `6-022` | `/groups/43` |
| `M5.20.r.plugin.websearch.reload.failure-policy` | `6-022` | `/groups/42` |
| `M5.20.r.plugin.websearch.transform.success` | `6-022` | `/groups/45` |
| `M5.20.r.plugin.websearch.transform.failure-policy` | `6-022` | `/groups/44` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X3
```

## E6-X4

**Добавление и выбор поискового провайдера**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.editor.websearch.add.success` | `6-022` | `/groups/19` |
| `M5.20.r.editor.websearch.add.failure-policy` | `6-022` | `/groups/18` |
| `M5.20.r.editor.websearch.default.get.success` | `6-022` | `/groups/21` |
| `M5.20.r.editor.websearch.default.get.failure-policy` | `6-022` | `/groups/20` |
| `M5.20.r.editor.websearch.default.set.success` | `6-022` | `/groups/23` |
| `M5.20.r.editor.websearch.default.set.failure-policy` | `6-022` | `/groups/22` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X4
```

## E6-X5

**Поиск через плагин, HTTP и модель**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.plugin.websearch.query.success` | `6-022` | `/groups/41` |
| `M5.20.r.plugin.websearch.query.failure-policy` | `6-022` | `/groups/40` |
| `M5.20.r.http.websearch.providers.success` | `6-022` | `/groups/27` |
| `M5.20.r.http.websearch.providers.failure-policy` | `6-022` | `/groups/26` |
| `M5.20.r.http.websearch.query.success` | `6-022` | `/groups/29` |
| `M5.20.r.http.websearch.query.failure-policy` | `6-022` | `/groups/28` |
| `M5.20.r.model.websearch.success` | `6-022` | `/groups/31` |
| `M5.20.r.model.websearch.failure-policy` | `6-022` | `/groups/30` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X5
```

## E6-X6

**Code Mode · поиск, чтение и пути**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.codemode.search.success` | `6-022` | `/groups/7` |
| `M5.20.r.codemode.search.failure-policy` | `6-022` | `/groups/6` |
| `M5.20.r.codemode.fetch.success` | `6-022` | `/groups/3` |
| `M5.20.r.codemode.fetch.failure-policy` | `6-022` | `/groups/2` |
| `M5.20.r.codemode.path.success` | `6-022` | `/groups/5` |
| `M5.20.r.codemode.path.failure-policy` | `6-022` | `/groups/4` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X6
```

## E6-X7

**Code Mode · вызов инструментов и выполнение**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.20.r.codemode.tools-call.success` | `6-022` | `/groups/9` |
| `M5.20.r.codemode.tools-call.failure-policy` | `6-022` | `/groups/8` |
| `M5.20.r.codemode.execute.success` | `6-022` | `/groups/1` |
| `M5.20.r.codemode.execute.failure-policy` | `6-022` | `/groups/0` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/extensions story_id E6-X7
```
