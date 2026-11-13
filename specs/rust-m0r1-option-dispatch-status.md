# M0.29.a — residual group dispatch

Статус: M0.29.a принят после artifact replay PASS и review CLEAR. Приняты только2handlerrecords; M0.29 остаётся частичной, M0:28/65.

A01 mcp:exit0/6.859s; A02 mcp unknown child:exit1/6.548s; A03 session:exit0/5.997s; A04 session unknown child:exit1/6.053s. Все завершились без timeout/signal/fallback. Строгие stdout/stderr frozen; новые параметры не приняты.

Первая подготовка остановилась до приложений из-за неверного формата source manifest в coordinator; исправлено с сохранением attempt. Во второй попытке четыре приложения завершились, затем producer finalizer выбросил KeyError artifact_manifest после cleanup. Исходный producer остаётся failed; его неизвестный cleanup status не превращён в success. Отдельный recovered report использует неизменные partial/observations/trace evidence и независимый read-only audit22nonrunning generations,11mandatory mappings,owned root absence/private namespace absence. Первое чтение namespace audit увидело временный holder; сохранено отдельно, последующий свежий audit подтверждён. Никаких повторных targets.

[Ledger](fixtures/rust-m0r1-option-rules/ledger.json):126 исходных rows,124 residuals,120parameters/391variants. Полный объём M0.29 сохранён. Parent partial; только два handler records допускаются к приёмке этой группы после PASS/CLEAR. [Public schema](rust-m0r1-option-dispatch-public-schema.md), [evidence](evidence/rust-m0r1-option-dispatch/report.json). Canonical bun run check PASS35/35. Native/fullcommand parity не заявляются.

Исправление публикации v1.0.4: прежняя matrix-source.json была семантически равна исходной матрице, но отличалась форматированием/bytes. Старый public set сохранён; новая копия точная: SHA25646619ef24b996914b3d4f54e54fa350ffd4c50e49de7ab790c18396a2fcb8de3,1327639bytes. Ledger/report/archive/index/bindings пересвязаны; captures/oracles/canonical payload audit и raw sources неизменны. Это исправление не принимает группу: свежий replay и affected review семи пробелов ещё требуются.

[Qualification](rust-m0r1-option-dispatch-qualification.json). Live parent ledger принимает ровно2handlerrecords; frozen replay ledger остаётся неизменным. Матрица846/123;969IDs/operations/variants сохранены. Следующая группа M0.29.b.
