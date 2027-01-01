# E6-D12 D110 v1.2 · M5.09.r.experimental.generate.image.error

Дельта к specs/rust-m5-model-context-d110-tester-v1.1.md. Остальные требования и проверки сохранены.

D110-R2. Отдельный постоянный 503, ровно четыре POST, последнее сообщение передаётся в Generate.ProviderRequestError overloaded. timeoutMs=40000, driver timeout 45. Отдельно 503 с x-should-retry:false и Retry-After: 2 даёт retryAfterMs:2000. С обоими заголовками retry-after-ms: 12.25 и Retry-After: 2 ожидается 13. Без измерений времени.

Сначала план, без запусков. M4, сервер 127.0.0.1, синтетические данные. Только rust/e2e/tests/model-context/d110*.ts, test_d110.py. Проверки проводит координатор прежними командами.
