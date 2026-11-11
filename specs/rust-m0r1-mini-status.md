# M0.13 — finite mini reference

**Принят конечный reference-профиль; итоговое ревью CLEAR.**
MINI01–07, briefs v1.0.8; независимый тест1/1,128.956с,
шесть настоящих PTY-клиентов160×40, четыре запроса к локальному провайдеру.

## Подтверждённое поведение

- Новый mini принимает ручной ввод, создаёт сессию и сохраняет точный ответ.
  Фактический default agent/model подтверждаются assistant и provider request;
  отсутствие optional SessionInfo refs не подменяется вымышленными значениями.
- Continue выбирает seeded session, до ввода показывает последние два seed-сообщения,
  сохраняет раннюю историю и добавляет одну пару user/assistant.
- Explicit-server fork создаёт отдельную top-level session с fork provenance,
  копирует полную историю с новыми ID, сохраняет source и применяет отличающиеся
  explicit agent/model. При --no-replay исторические маркеры не выводятся.
- Default replay показывает четыре seed-маркера, продолженный запрос и сохранённый
  ответ. Новых admissions/provider requests нет, прежние истории/identity сохранены.
- Demo /fmt text показывает отдельный результат, создаёт одну пустую реальную
  сессию, сохраняет ранние истории и не обращается к провайдеру.
- Два Escape: первый показывает hint, второй прерывает активное исполнение.
  active/inbox пусты до освобождения fixture, outcome interrupted,
  durable assistant `MINI_INTERRUPT_FIRST ` с trailing space и aborted/Step interrupted.
  FIRST оценивается по полной фазе, включая вывод после exit; до Escape он не требуется.
- Все шесть клиентов нормально завершаются через /exit с exit0, без fallback,
  отдельный stderr пуст. Реальные lifecycle/partial streams и final VT сохранены.

## Проверки и ограничения

Положительные ответы fixture завершаются сразу; удерживается только interrupt.
Показ FIRST до завершения положительного ответа не квалифицируется этим профилем.
Сохраняются полные история/времена durable messages, configuration bytes и identity;
проверены provider model/prompt, plugin/catalog preflight и очистка listener/handlers.
Независимый OSwitness: одно живое поколение, затем original nonrunning/root absent.
Код завершения daemon не заявляется. Canonical Bun35/35 cached3.346с;
production/shared helpers не менялись. Полный Rust/CLI/platform parity открыт.

R1v104 FAIL0.028с: premature bootstrap mkdir нарушил install precondition;
приложения и шесть сценариев не запускались. R2v105 FAIL139.018с: неразрешённые
positive FIRST barriers закрыли fixture без finish, вызвали retries и timeout NEW;
пять последующих фаз не запускались. Это не доказательство дефекта approved
positive profile. После двух failures analyst перепроверил BOTH briefs.
R3v106 FAIL122.472с: все6 CLI exit0 и4request, но temporal assertion выявил
переставленные timestamps теста (~2.5us); поздние interrupt-history и final shared
assertions не выполнены. Исправление записи времени не ослабляет сравнение.
R4v106 FAIL125.476с: все6normalexit0, но ошибочная проверка потери истории
в provider context при UI replay-limit остановила поздние проверки.
После R3/R4 analyst повторно перепроверил BOTH briefs: UI replay controls
не обрезают model context; вместо этого проверяются полная известная история
и copied assistant answer в wire requests.
R5v107 PASS127.322с, но initial review потребовал MINI07 preflight-before-assert
retention и отказ при expired quit deadline даже после exit0; текущие6клиентов
были внутри bounds. R5 сохраняет PASS, не заменяя требуемый полный R6.
Исходные результаты/ошибки не переименованы в PASS.

Initial quick capture не является приёмкой: ранние replay/demo frames были
неполными, наблюдался fixture tail reset; полный исходный stderr того capture
не был сохранён, ограничение явно записано. Corrected capture подтвердил шесть фаз.
Полные сохранённые JSON/provider/config/system/rawPTY/log originals private/hash-bound;
public archive содержит отдельные recursive projections и fixture definitions.
Все использованные credentials синтетические; платных модельных запросов нет.

[Qualification](rust-m0r1-mini-qualification.json),
[manifest](evidence/rust-m0r1-mini/manifest.json),
[public archive](evidence/rust-m0r1-mini/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-mini/matrix-reconciliation.json).

Матрица799accepted/170missing; все969IDs и original operations/variants
сохранены,11parameterresiduals missing/partialM0.29, wholecommands0.
RUN09 остаётся открыт в M6.12. Следующий пункт **M0.14 serve**.
