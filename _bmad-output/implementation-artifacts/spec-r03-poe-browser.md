---
status: done
baseline_commit: 9286b88a293220cf0cf1013b5ae56923206daae2
story_key: 1-006
atomic_task: M0.32.r03.provider-poe.browser
review_loop_iteration: 1
---

# Ограниченный контракт Core Poe browser

Given закреплённый baseline, when callback/exchange/expiry изучены, then десять K
сохраняют PKCE/state/issuer, нормализацию ключа и его срок. Hook существует как
expiry guard; серверное renewal source N/A не означает отсутствующий hook.
Given истёкший ключ, when guard отклоняет resolve, then сохранённые credential и
connection не считаются удалёнными. Это K/shared N, не literal Poe expiry execution.
Given принятые акты, when переиспользованы7N, then literal begin/cancel и общие Auth/
Console исходы не превращаются в cloud completion/expiry. Остальные13ID сохраняются.

Координатор владеет docs/evidence specs/rust-m0r3-poe-browser-*; production/tests NONE.
Нужны свежая publicQA, source review, canonical/format. Новый Original не нужен:
нет неизвестного детерминированного вопроса. Raw roster только hash, ID view отдельно.

## Review Triage Log

CLEAR PO01–06/10K/58hashrefs. QA2 и format2 PASS; canonical1 PASS4.196s переиспользован при6неизменных входах. Лист принят2; ошибка1 checker сохранена.
