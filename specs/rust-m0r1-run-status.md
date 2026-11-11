# M0.12 — deterministic run reference

**Принята конечная referencecharacterization, final review CLEAR.** RUN01–08,
briefs v1.0.8. Independent characterization **1/1 PASS,82.067с**,
семь CLI calls/семь localhostproviderrequests/шесть сессий. Это НЕ all-functionalPASS.

## Подтверждённое поведение

- Plain: exit0, stdout RUN_PLAIN_FIRST RUN_PLAIN_LAST+LF; зафиксированный stderr stepheading.
- JSON/continue/fork/file: exit0, завершённая история и точный ответ. Каждый JSON
  оценивается отдельно: требуемые start/text/finish дают functionalPASS; фактические
  start/text либо text-only дают functionalFAIL. Текущий запуск: JSON: FAIL; CONTINUE: PASS; FORK: PASS; FILE: FAIL; FAILURE: FAIL.
- Continue повторно использует J и добавляет ровно одну пару user/assistant.
- Fork создаёт новую top-level session с fork.sessionID/boundary, копирует историю
  с новыми ID без других изменений; source export полностью сохранён.
- Owned textfile содержит ATTACH_MARKER, admitted text имеет точный объявленный
  filewrapper; private provider input содержит prompt и filecontent.
- SIGINT после providerfirstflush/publicactive/incompleteassistant: один сигнал,
  exit130, nofallback, active/inboxempty ДО освобожденияfixture; outcomeinterrupted,
  durablepartialanswer и abortederror.
- Provider400: exit1, точный provider.invalid-request/status400 в выводе и истории,
  outcomefailed, один запрос безretry. Error-only вывод — functionalFAIL missingstart.

Строгие поля событий/ID/timestamps/model/usage, история, конфигурация, identity,
providercounts и cleanup проверены. Неполные sequences допускаются только для
правдивой характеризации source, не как функциональный успех. Другие формы fail.

## Доказательства и проверки

Frozen TestMcpList/runtime/provider publiccontract переиспользованы; production и
sharedhelpers не менялись. Только выделенный e2e module и документация.
Внешний OSwitness подтвердил один live generation по PID/start identity/ownedCWD,
затем originalnonrunning/rootabsent. SIGINT-клиент reaped; fixturelistener/handlers
завершены. OSdaemonexitcode не заявляется. Bun35/35,cached,3.459с; AST/globalnames/
diff и полный SHA256 audit PASS.

R1v105 FAIL72.345с: FILEtext-only, negativecases не запускались. R2v106 FAIL97.331с:
ошибка fixturecompletionflag, RUN07 не запускался. R3v107 FAIL81.810с: error-only,
поздние failurehistory assertions не достигнуты. R4v108 characterizationPASS81.850с,
но review потребовал исправить запись сбоев RUN06. Все оригиналы сохранены с
исходными verdict/coverage. После source-наблюдений analyst уточнял BOTH briefs;
после двух failedattempts перепроверил rootproblem. Перед финальными прогонами
свежий tester получил только очищенный publiccontract/companions/свой testmodule.
RUN08 launch/timeout/partial-stream/reapfacts теперь сохраняются до propagation.

Original JSON, provider bodies/systemtext/globalconfig/rawlogs приватны/hash-bound.
Публикуются отдельные recursiveprojections с точными хешами оригиналов; sensitive
runtimefields/вложенныйstderr/encodedbytes очищены, nonsensitivevalues сохранены.
Исполняемые fixturedefinitions публичны; реальные ключи/учётные записи/пользовательские
файлы не использовались, внешние модели/платные запросы отсутствовали.

[Qualification](rust-m0r1-run-qualification.json),
[manifest](evidence/rust-m0r1-run/manifest.json),
[public archive](evidence/rust-m0r1-run/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-run/matrix-reconciliation.json).

## RUN09

**Открыто, M6.12.** Целевой Rust CLI должен выдавать полный positiveJSON
step_start/text/step_finish и полный providerfailureJSON step_start/error.
Immutable source теряет queued start/finish при завершении; известны counterexamples
heldJSON missingfinish, FILEtext-only и failureerror-only. Каждый — functionalFAIL
при успешной referencecharacterization. Все counterexamples остаются доказательством
открытого дефекта даже если другой запуск выдаёт полную последовательность.

Матрица798accepted/171missing, все969ID/originaloperations/inputvariants сохранены;
15parameterresiduals missing/partialM0.29, wholecommands0. Tools/reasoning/permissions/
media/retry/platformbreadth и полная Rust parity открыты. Следующий пункт **M0.13 mini**.
