---
id: SPEC-E6-S
companions:
  - ../rules.md
sources: []
---

# Провайдеры AI SDK

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Модели конкретного пакета доступны через Bun, Rust получает совместимые события и ошибки. Проверить закреплённые версии, зависимости и применимые ячейки AI SDK из M5.03. Метаданные реестра сами по себе не подтверждают запуск пакета.

Один запуск охватывает только один выбранный раздел `E6-S…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**AI SDK** · [Перечень 6-004](../../../../specs/evidence/rust-m5/6-004/manifest.json.gz) · [Акт M5.04.r000](../../../../specs/evidence/rust-m5/6-004/attempt-05.json) · Эталон M0.33

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `models` | M5.04.r000, M5.01 | Сверить каталог, сведения о модели и ошибки. |
| `stream` | M5.04.r000 | Сверить порядок, содержимое и последнее событие потока. |
| `abort` | M5.04.r000 | Подтвердить ожидаемый результат отмены и закрытие потока. |
| `resources` | M5.04.r000 | Проверить создание и освобождение ресурсов. |
| `errors` | M5.04.r000 | Сверить публичную ошибку провайдера без утечки секретов. |

## E6-S1

**AIHubMix**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.aihubmix.models` | `6-004` | `/operations/2` |
| `M5.04.r.aihubmix.stream` | `6-004` | `/operations/4` |
| `M5.04.r.aihubmix.abort` | `6-004` | `/operations/0` |
| `M5.04.r.aihubmix.resources` | `6-004` | `/operations/3` |
| `M5.04.r.aihubmix.errors` | `6-004` | `/operations/1` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S1
```

## E6-S2

**Claude Agent**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.claude-agent.models` | `6-004` | `/operations/7` |
| `M5.04.r.claude-agent.stream` | `6-004` | `/operations/9` |
| `M5.04.r.claude-agent.abort` | `6-004` | `/operations/5` |
| `M5.04.r.claude-agent.resources` | `6-004` | `/operations/8` |
| `M5.04.r.claude-agent.errors` | `6-004` | `/operations/6` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S2
```

## E6-S3

**GitLab**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.gitlab.models` | `6-004` | `/operations/12` |
| `M5.04.r.gitlab.stream` | `6-004` | `/operations/14` |
| `M5.04.r.gitlab.abort` | `6-004` | `/operations/10` |
| `M5.04.r.gitlab.resources` | `6-004` | `/operations/13` |
| `M5.04.r.gitlab.errors` | `6-004` | `/operations/11` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S3
```

## E6-S4

**Merge Gateway**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.merge-gateway.models` | `6-004` | `/operations/17` |
| `M5.04.r.merge-gateway.stream` | `6-004` | `/operations/19` |
| `M5.04.r.merge-gateway.abort` | `6-004` | `/operations/15` |
| `M5.04.r.merge-gateway.resources` | `6-004` | `/operations/18` |
| `M5.04.r.merge-gateway.errors` | `6-004` | `/operations/16` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S4
```

## E6-S5

**QVAC**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.qvac.models` | `6-004` | `/operations/22` |
| `M5.04.r.qvac.stream` | `6-004` | `/operations/24` |
| `M5.04.r.qvac.abort` | `6-004` | `/operations/20` |
| `M5.04.r.qvac.resources` | `6-004` | `/operations/23` |
| `M5.04.r.qvac.errors` | `6-004` | `/operations/21` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S5
```

## E6-S6

**Salad Cloud**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.salad-cloud.models` | `6-004` | `/operations/27` |
| `M5.04.r.salad-cloud.stream` | `6-004` | `/operations/29` |
| `M5.04.r.salad-cloud.abort` | `6-004` | `/operations/25` |
| `M5.04.r.salad-cloud.resources` | `6-004` | `/operations/28` |
| `M5.04.r.salad-cloud.errors` | `6-004` | `/operations/26` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S6
```

## E6-S7

**SAP AI Core**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.sap-ai-core.models` | `6-004` | `/operations/32` |
| `M5.04.r.sap-ai-core.stream` | `6-004` | `/operations/34` |
| `M5.04.r.sap-ai-core.abort` | `6-004` | `/operations/30` |
| `M5.04.r.sap-ai-core.resources` | `6-004` | `/operations/33` |
| `M5.04.r.sap-ai-core.errors` | `6-004` | `/operations/31` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S7
```

## E6-S8

**IBM watsonx**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.04.r.watsonx.models` | `6-004` | `/operations/37` |
| `M5.04.r.watsonx.stream` | `6-004` | `/operations/39` |
| `M5.04.r.watsonx.abort` | `6-004` | `/operations/35` |
| `M5.04.r.watsonx.resources` | `6-004` | `/operations/38` |
| `M5.04.r.watsonx.errors` | `6-004` | `/operations/36` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/sdk story_id E6-S8
```
