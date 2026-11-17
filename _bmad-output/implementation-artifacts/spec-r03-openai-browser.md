---
status: done
baseline_commit: ab9fd3ccbd8d7e51bda8249a475b77b8b0d57047
story_key: 1-006
atomic_task: M0.32.r03.provider-openai.chatgpt-browser
review_loop_iteration: 1
---

# Ограниченный контракт Core OpenAI browser

Given закреплённый baseline и принятые наблюдения, when контракт браузерной OAuth
авторизации сопоставлен с источниками, then десять K и восемь переиспользованных N
сохраняют точные границы: native OpenAI существует отдельно, PKCE/listener/claims и
refresh описаны точно, literal cloud completion/refresh не объявляются выполненными.
Given все14ID, when этот лист принимается, then остальные13обязательств и whole
r03/M0.32/Epic false сохраняются. Headless/model/transport остаются отдельно.

Координатор пишет акты/проекции в specs/rust-m0r3-openai-browser-* и evidence;
production/tests не меняются. Нужны свежая publicQA, source review, canonical/format.
Новый Original/runtime не требуется: неизвестного детерминированного вопроса нет.

## Review Triage Log

CLEAR OB01–06/10K/59hashrefs. QA4 и format4 PASS; canonical2 PASS4.188s переиспользован при5неизменных входах. Лист принят4; попытки1–3 сохранены. Ошибка1 генерации private native-row binding сохранена;
попытка2 использует действительный inventory_id, без изменения требований.
