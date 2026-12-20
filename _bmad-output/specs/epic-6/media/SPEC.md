---
id: SPEC-E6-M
companions:
  - ../rules.md
sources: []
---

# Изображения, речь и видео

[Все мини-эпики](../README.md) · [Правила и приёмка](../rules.md) · [Журнал](../../../implementation-artifacts/epic-6-execution.json)

Пользователь получает медиарезультат сразу, частями или через фоновое задание. Для каждого маршрута использовать закреплённые данные конкретной модели. Для потока проверить конец и отмену, для очереди — возобновление и отсутствие работы после отмены. Отдельно указывать различия версий.

Один запуск охватывает только один выбранный раздел `E6-M…`. Выполнять строки этого раздела по очереди. Уже принятые ID пропускать. После последней строки остановиться.

## Источники и критерии

**Медиа сразу** · [Перечень 6-005](../../../../specs/evidence/rust-m5/6-005/manifest.json.gz) · [Акт M5.05.r000](../../../../specs/evidence/rust-m5/6-005/attempt-02.json) · Эталон M0.34

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `body-result` | M5.05.r000 | Сверить запрос и результат для каждой указанной модели. |
| `errors` | M5.05.r000 | Сверить ошибки модели и транспорта. |

**Потоковые медиа** · [Перечень 6-006](../../../../specs/evidence/rust-m5/6-006/manifest.json.gz) · [Акт M5.06.r000](../../../../specs/evidence/rust-m5/6-006/attempt-02.json) · Эталон M0.34

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `frames` | M5.06.r000 | Сверить порядок и значения всех декодированных фрагментов. |
| `termination` | M5.06.r000 | Различить штатное завершение и обрыв потока. |
| `cancel` | M5.06.r000, M4 | Проверить остановку источника и освобождение ресурсов. |
| `errors` | M5.06.r000 | Проверить ошибку на стороне потребителя и закрытие потока. |

**Медиа в очереди** · [Перечень 6-007](../../../../specs/evidence/rust-m5/6-007/manifest.json.gz) · [Акт M5.07.r000](../../../../specs/evidence/rust-m5/6-007/attempt-01.json) · Эталон M0.34

| Окончание ID | Зависимость | Что проверить |
|---|---|---|
| `submit` | M5.07.r000 | Сверить запрос, идентификатор и начальное состояние задания. |
| `poll-resume` | M5.07.r000 | Сверить промежуточные состояния, возобновление и завершение. |
| `cancel-error` | M5.07.r000, M4 | Проверить, что отмена или конечная ошибка останавливает работу. |

## E6-M1

**Deepgram · распознавание речи одним запросом**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.05.r.deepgram-transcription.body-result` | `6-005` | `/operations/0` |
| `M5.05.r.deepgram-transcription.errors` | `6-005` | `/operations/1` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M1
```

## E6-M2

**Google и Meta · изображения одним запросом**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.05.r.google-images.body-result` | `6-005` | `/operations/2` |
| `M5.05.r.google-images.errors` | `6-005` | `/operations/3` |
| `M5.05.r.meta-images.body-result` | `6-005` | `/operations/4` |
| `M5.05.r.meta-images.errors` | `6-005` | `/operations/5` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M2
```

## E6-M3

**Stability, xAI и Z.AI · изображения одним запросом**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.05.r.stability-images.body-result` | `6-005` | `/operations/6` |
| `M5.05.r.stability-images.errors` | `6-005` | `/operations/7` |
| `M5.05.r.xai-images.body-result` | `6-005` | `/operations/8` |
| `M5.05.r.xai-images.errors` | `6-005` | `/operations/9` |
| `M5.05.r.zai-images.body-result` | `6-005` | `/operations/10` |
| `M5.05.r.zai-images.errors` | `6-005` | `/operations/11` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M3
```

## E6-M4

**Cartesia и Deepgram · потоковый синтез речи**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.06.r.cartesia-speech.frames` | `6-006` | `/operations/2` |
| `M5.06.r.cartesia-speech.termination` | `6-006` | `/operations/3` |
| `M5.06.r.cartesia-speech.cancel` | `6-006` | `/operations/0` |
| `M5.06.r.cartesia-speech.errors` | `6-006` | `/operations/1` |
| `M5.06.r.deepgram-speech.frames` | `6-006` | `/operations/6` |
| `M5.06.r.deepgram-speech.termination` | `6-006` | `/operations/7` |
| `M5.06.r.deepgram-speech.cancel` | `6-006` | `/operations/4` |
| `M5.06.r.deepgram-speech.errors` | `6-006` | `/operations/5` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M4
```

## E6-M5

**ElevenLabs · потоковый синтез речи**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.06.r.elevenlabs-speech.frames` | `6-006` | `/operations/10` |
| `M5.06.r.elevenlabs-speech.termination` | `6-006` | `/operations/11` |
| `M5.06.r.elevenlabs-speech.cancel` | `6-006` | `/operations/8` |
| `M5.06.r.elevenlabs-speech.errors` | `6-006` | `/operations/9` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M5
```

## E6-M6

**Google · потоковый синтез и распознавание речи**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.06.r.google-speech.frames` | `6-006` | `/operations/14` |
| `M5.06.r.google-speech.termination` | `6-006` | `/operations/15` |
| `M5.06.r.google-speech.cancel` | `6-006` | `/operations/12` |
| `M5.06.r.google-speech.errors` | `6-006` | `/operations/13` |
| `M5.06.r.google-transcription.frames` | `6-006` | `/operations/18` |
| `M5.06.r.google-transcription.termination` | `6-006` | `/operations/19` |
| `M5.06.r.google-transcription.cancel` | `6-006` | `/operations/16` |
| `M5.06.r.google-transcription.errors` | `6-006` | `/operations/17` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M6
```

## E6-M7

**OpenAI · потоковый синтез и распознавание речи**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.06.r.openai-speech.frames` | `6-006` | `/operations/26` |
| `M5.06.r.openai-speech.termination` | `6-006` | `/operations/27` |
| `M5.06.r.openai-speech.cancel` | `6-006` | `/operations/24` |
| `M5.06.r.openai-speech.errors` | `6-006` | `/operations/25` |
| `M5.06.r.openai-transcription.frames` | `6-006` | `/operations/30` |
| `M5.06.r.openai-transcription.termination` | `6-006` | `/operations/31` |
| `M5.06.r.openai-transcription.cancel` | `6-006` | `/operations/28` |
| `M5.06.r.openai-transcription.errors` | `6-006` | `/operations/29` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M7
```

## E6-M8

**OpenAI · потоковая генерация изображений**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.06.r.openai-images.frames` | `6-006` | `/operations/22` |
| `M5.06.r.openai-images.termination` | `6-006` | `/operations/23` |
| `M5.06.r.openai-images.cancel` | `6-006` | `/operations/20` |
| `M5.06.r.openai-images.errors` | `6-006` | `/operations/21` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M8
```

## E6-M9

**AssemblyAI · распознавание речи в очереди**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.07.r.assemblyai-transcription.submit` | `6-007` | `/operations/2` |
| `M5.07.r.assemblyai-transcription.poll-resume` | `6-007` | `/operations/1` |
| `M5.07.r.assemblyai-transcription.cancel-error` | `6-007` | `/operations/0` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M9
```

## E6-M10

**BFL, fal и Replicate · изображения в очереди**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.07.r.bfl-images.submit` | `6-007` | `/operations/5` |
| `M5.07.r.bfl-images.poll-resume` | `6-007` | `/operations/4` |
| `M5.07.r.bfl-images.cancel-error` | `6-007` | `/operations/3` |
| `M5.07.r.fal-images.submit` | `6-007` | `/operations/8` |
| `M5.07.r.fal-images.poll-resume` | `6-007` | `/operations/7` |
| `M5.07.r.fal-images.cancel-error` | `6-007` | `/operations/6` |
| `M5.07.r.replicate-images.submit` | `6-007` | `/operations/17` |
| `M5.07.r.replicate-images.poll-resume` | `6-007` | `/operations/16` |
| `M5.07.r.replicate-images.cancel-error` | `6-007` | `/operations/15` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M10
```

## E6-M11

**Stability · увеличение разрешения в очереди**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.07.r.stability-upscale.submit` | `6-007` | `/operations/23` |
| `M5.07.r.stability-upscale.poll-resume` | `6-007` | `/operations/22` |
| `M5.07.r.stability-upscale.cancel-error` | `6-007` | `/operations/21` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M11
```

## E6-M12

**fal и Runway · видео в очереди**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.07.r.fal-video.submit` | `6-007` | `/operations/11` |
| `M5.07.r.fal-video.poll-resume` | `6-007` | `/operations/10` |
| `M5.07.r.fal-video.cancel-error` | `6-007` | `/operations/9` |
| `M5.07.r.runway-video.submit` | `6-007` | `/operations/20` |
| `M5.07.r.runway-video.poll-resume` | `6-007` | `/operations/19` |
| `M5.07.r.runway-video.cancel-error` | `6-007` | `/operations/18` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M12
```

## E6-M13

**Google и xAI · видео в очереди**

| Исходная задача и бюджет | История | Строка перечня |
|---|---|---|
| `M5.07.r.google-video.submit` | `6-007` | `/operations/14` |
| `M5.07.r.google-video.poll-resume` | `6-007` | `/operations/13` |
| `M5.07.r.google-video.cancel-error` | `6-007` | `/operations/12` |
| `M5.07.r.xai-video.submit` | `6-007` | `/operations/26` |
| `M5.07.r.xai-video.poll-resume` | `6-007` | `/operations/25` |
| `M5.07.r.xai-video.cancel-error` | `6-007` | `/operations/24` |

Запуск отдельным запросом из корня проекта

```text
$bmad-build-auto папка _bmad-output/specs/epic-6/media story_id E6-M13
```
