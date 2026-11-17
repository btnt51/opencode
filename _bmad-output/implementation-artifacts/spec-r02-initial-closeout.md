---
title: 'Эпик 1: сводная приёмка начального обнаружения провайдеров'
type: chore
created: '2026-11-17'
status: complete
baseline_commit: 6fdfe450278c6451fd5021a863c613d84e6500f4
route: dispatch
review_loop_iteration: 0
context:
  - specs/rust-m0r2-initial-closeout-implementation-brief-v1a.md
  - specs/rust-m0r2-initial-closeout-tester-brief-v1a.md
  - specs/rust-m0r2-initial-closeout-public-operation-v1a.md
---

## Intent

Пять остаточных начальных операций r02 получили самостоятельные акты приёмки.
Историческая discovery-reconciliation сохраняет прежние пять открытых N-вопросов
и не является текущим решением о завершении r02. Нужно связать принятые результаты
в явный, проверяемый сводный акт перед зависимой стори 1-006.

Результат — новые документы и конечный валидатор публичных JSON-артефактов.
Нового исполнения Original не требуется: сводный акт добавляет решение о полноте,
а не новые наблюдения. Все прежние акты, исходные coverage и бюджеты сохраняются.

## Boundaries

CL01–CL06: двенадцать принятых источников, восемнадцать effective coverage rows,
точные привязки K/N, двадцать неизменённых broader owners, прежние общие счётчики.
Только пять прежних open_N получают covered_K_N. Тринадцать остальных строк
сохраняют исторические статусы и границы. Весь r02 принимается только после проверки
всех входов; весь M0.32 и эпик остаются незавершёнными.

Не входят новые provider login/refresh/logout, каталог, wire/media, cache/lifetime,
platform или arbitrary-plugin наблюдения. Literal и source/composed доказательства
различаются; runtime attempt и acceptance attempt не смешиваются.

## Ownership and paths

Координатор создаёт новые specs/rust-m0r2-initial-closeout-qualification.json,
specs/rust-m0r2-initial-closeout-reference.md и артефакты в
specs/evidence/rust-m0r2-initial-closeout/. Он сохраняет обе версии brief, замораживает
публичные oracle/candidate до работы тестера и ведёт ledger/execution overlay.

Тестер со свежим контекстом владеет только rust/e2e/tests/discovery-initial-closeout/:
публичный validate.py и meaningful test_*.py. Он получает только публичный
brief, schema и замороженные публичные JSON, без исходников реализации или других
fixtures. Ревьюер получает оба brief и итоговый diff; работает без правок.

Production-код не меняется. Нет сетевых запросов, серверов, credentials, модели или
нового запуска Original. Новый budget_id M0.32.r02.closeout: попытка 1/14 после
проверки точных имён, aliases и истории предложенных путей. Все десять прежних
компонентных бюджетов остаются самостоятельными.

## Tasks and acceptance

- [x] Заморозить два согласованных brief и точную публичную schema.
- [x] Проверить двенадцать канонических актов и их хэши; создать oracle/candidate.
- [x] Сохранить все восемнадцать claims, пять изменений и двадцать owners.
- [x] Выполнить план тестера, положительный случай и meaningful negative mutations.
- [x] Получить детерминированный отчёт валидации, canonical check и независимое CLEAR.
- [x] Записать сводную приёмку, ссылки статуса, ledger и локальный коммит.
- [x] Продолжить стори 1-006 и остальные стори эпика.

Given полный принятый набор источников, when валидатор получает candidate/oracle,
then он сохраняет PASS и выходит0. Given пропуск EXTERNAL, неверный baseline/hash,
неполный/повторный claim, ложное K→N, потеря owner или whole_M032:true, when выполняется
валидация, then сохраняется соответствующий FAIL и выход1.

## Verification

Первый неожиданный failed check завершает попытку. Валидатор и unit checks запускаются
из собственного каталога тестов; root bun run check — общий canonical check. Source
provenance проверяется координатором/ревьюером отдельно от публичного валидатора.
Контракт и финальное ревью должны быть выполнены до приёмки; исходные исторические
статусы и общие числа не повышаются автоматически.

## Contract and source checkpoint

Paired v1a settled and public oracle/candidate frozen before the fresh tester starts.
Projection preserves exactly id/status/owner/limits; full historical rows stay immutable.
Source gate verifies12accepted canonicalacts,78DIRECT IDs,16ADC IDs,16IAM IDs,4LOCAL
cases,AV component3/server5 distinction and20unchanged owners. Alibaba accepted3/N2,
EXTERNAL accepted8/N7 and all other runtime origins remain explicit. No newOriginal.

## Final verification

Accepted attempt2:21/21unit methods3.729s,six CLIchecks0.167s,canonical4.09s,git-format
PASS andreviewCLEAR. Reviewer verified12acceptedauthorities/42hashes,18projections,
five statuschanges and20unchangedowners. Zero newOriginal executions. Whole r02true;
wholeM032/Epicfalse/globalcountsunchanged. Epic remains5/174; story1-006 startsnext.
