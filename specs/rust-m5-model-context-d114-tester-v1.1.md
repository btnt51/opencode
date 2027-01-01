# E6-D12 D114 v1.1 · M5.09.r.experimental.generate.decisions.error

Дельта к specs/rust-m5-model-context-d114-tester-v1.0.md. Остальные требования и проверки сохранены.

D114-R2. HTTP 200 и все правильные имена, но по отдельности чужой choice, неполные вероятности, другой тип ответа, score вне шкалы, нечисловой ключ "bad" вместо уровня. Ожидать Generate.ProviderRequestError, providerID p, reason provider, message Decision answers do not match the requested questions, без status и retryAfterMs. После каждого отказа успешный запрос. Для отсутствующего имени сохранить прежнее сообщение System One answers do not match the requested questions.

Сначала план, без запусков. M4, сервер 127.0.0.1, синтетические данные. Только rust/e2e/tests/model-context/d114*.ts, test_d114.py. Проверки проводит координатор прежними командами.
