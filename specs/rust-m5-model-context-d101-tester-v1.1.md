# E6-D11 D101 v1.1 · M5.09.r.generate.text.transform-order

Дельта к specs/rust-m5-model-context-d101-tester-v1.0.md. Остальные требования, пути и проверки сохранены.

D101-R1/R2. В ctx.model.transform через editor.update изменить modelID на Model.ID.make("mapped"), сохранив id:"m". При запросе p/m локальный SDK должен получить "mapped". После снятия или закрытия области повторный запрос p/m передаёт "m". Проверять журнал SDK, точный результат, прежние проверки default и финализации. D104 выполнить оба исхода.

Сначала план, без запусков.
