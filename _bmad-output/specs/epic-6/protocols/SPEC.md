---
id: SPEC-E6-P
companions:
  - ../rules.md
sources: []
---

# Протоколы моделей

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Пользователь выбирает модель, получает поток ответа, вызывает инструмент и продолжает диалог. При отмене поток закрывается. Для каждого протокола сверить все назначенные ячейки, включая ошибки и кеш. Переданные AI SDK ячейки разбираются отдельно в разделе SDK.

Один запуск охватывает только один выбранный раздел `E6-P…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**Нативные протоколы** · [Перечень 6-003](../../../../specs/evidence/rust-m5/6-003/manifest.json.gz) · [Акт M5.03.r000](../../../../specs/evidence/rust-m5/6-003/attempt-06.json) · Эталон M0.33

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `text` | M5.03.r000, адаптер M2 для совпадающего протокола | Сопоставить запрос, текст, порядок событий и завершение потока с эталоном. |
| `tools` | M5.03.r000 | Сверить аргументы, вызов и передачу результата инструмента. |
| `usage-cache` | M5.03.r000 | Сверить поля, единицы, явные нули и пропуски в учёте токенов и кеша. |
| `reasoning-continuation` | M5.03.r000 | Сохранить границы фрагментов, метаданные и порядок продолжения ответа. |
| `errors` | M5.03.r000 | Сверить ошибки и отмену. Убедиться, что поток закрылся. |

## E6-P1

**Meta Responses**

Сначала сверить [сохранённую попытку Meta](../resume-meta.md). Для уже принятой строки применить её акт.

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.03.r.meta-responses.text` | `6-003` | `/groups/42` |
| `M5.03.r.meta-responses.tools` | `6-003` | `/groups/43` |
| `M5.03.r.meta-responses.usage-cache` | `6-003` | `/groups/44` |
| `M5.03.r.meta-responses.reasoning-continuation` | `6-003` | `/groups/41` |
| `M5.03.r.meta-responses.errors` | `6-003` | `/groups/40` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/protocols story_id E6-P1
```

## E6-P2

**Alibaba Responses**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.03.r.alibaba-responses.text` | `6-003` | `/groups/12` |
| `M5.03.r.alibaba-responses.tools` | `6-003` | `/groups/13` |
| `M5.03.r.alibaba-responses.usage-cache` | `6-003` | `/groups/14` |
| `M5.03.r.alibaba-responses.reasoning-continuation` | `6-003` | `/groups/11` |
| `M5.03.r.alibaba-responses.errors` | `6-003` | `/groups/10` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/protocols story_id E6-P2
```

## E6-P3

**Gemini**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.03.r.gemini.text` | `6-003` | `/groups/27` |
| `M5.03.r.gemini.tools` | `6-003` | `/groups/28` |
| `M5.03.r.gemini.usage-cache` | `6-003` | `/groups/29` |
| `M5.03.r.gemini.reasoning-continuation` | `6-003` | `/groups/26` |
| `M5.03.r.gemini.errors` | `6-003` | `/groups/25` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/protocols story_id E6-P3
```

## E6-P4

**Amazon Bedrock Converse**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.03.r.bedrock-converse.text` | `6-003` | `/groups/22` |
| `M5.03.r.bedrock-converse.tools` | `6-003` | `/groups/23` |
| `M5.03.r.bedrock-converse.usage-cache` | `6-003` | `/groups/24` |
| `M5.03.r.bedrock-converse.reasoning-continuation` | `6-003` | `/groups/21` |
| `M5.03.r.bedrock-converse.errors` | `6-003` | `/groups/20` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/protocols story_id E6-P4
```
