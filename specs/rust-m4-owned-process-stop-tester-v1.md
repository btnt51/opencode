# 5-033 / M4.06.r04 — публичный контракт v1

Сначала представить план. Изменяемая область — `rust/e2e/tests/native-process/test_stop.py`. Документированный public Agent alias. Координатор предоставляет fresh project, artifacts и binaries в isolated PID context. Профиль — explicit logical shell без configured permission, filesystem и network policies.

**STOP01.** `shell.create` с timeout 10000 запускает bounded benign `printf 'READY\n'; (sleep 2; printf 'LEAK\n' > ABS_OWNED_MARKER) & wait`. Marker — заранее отсутствующий путь в owned artifacts. Дождаться running/READY, зарегистрировать read-only PID/start identity лидера и минимум одного его потомка в той же группе. `shell.stop {shellID:ID}` получает ok/result null без public PID input. Agent отвечает на последующие requests.

**STOP02.** После удаления get и output прежнего handle дают NOT_FOUND. Leader reaped, наблюдавшиеся исходные PID generations не выполняются. Через три секунды от старта owned marker отсутствует. Project не меняется.

**STOP03.** Сохранять captures до assertions. Failure cleanup управляет только собственными ресурсами. Сохранить primary failure при ошибке persistence. Проверить public close/reap и закрытые readers/pipes.

Tester выполняет static/AST. Координатор выполняет runtime и связывает принятый Original DELETE receipt. Повторный stop и stop неизвестного handle принадлежат 5-034. Прежние spawn/status/output и trusted-shell regressions проверяет координатор.
