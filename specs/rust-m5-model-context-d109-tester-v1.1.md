# E6-D12 D109 v1.1 · M5.09.r.experimental.generate.image.transform-order

Дельта к specs/rust-m5-model-context-d109-tester-v1.0.md. Остальные требования и проверки сохранены.

D109-R2. Добавить к settings apiKey:"fixture", accessToken:"fixture-access", authToken:"fixture-auth" и безобидный параметр. Проверить Bearer fixture, отсутствие обоих токенов и ключей авторизации в JSON, сохранение обычного параметра. Дополнительно aspect:"0:1" передаётся буквально. Нестандартное значение resolution передаётся как 1k.

Сначала план, без запусков. M4, сервер 127.0.0.1, синтетические данные. Только rust/e2e/tests/model-context/d109*.ts, test_d109.py. Проверки проводит координатор прежними командами.
