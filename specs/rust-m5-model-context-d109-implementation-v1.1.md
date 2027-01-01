# E6-D12 D109 v1.1 · M5.09.r.experimental.generate.image.transform-order

Дельта к specs/rust-m5-model-context-d109-implementation-v1.0.md. Остальные требования и проверки сохранены.

D109-R2. Добавить к settings apiKey:"fixture", accessToken:"fixture-access", authToken:"fixture-auth" и безобидный параметр. Проверить Bearer fixture, отсутствие обоих токенов и ключей авторизации в JSON, сохранение обычного параметра. Дополнительно aspect:"0:1" передаётся буквально. Нестандартное значение resolution передаётся как 1k.

К по 0cb1d0f04eade50562487292f53f5146cb07734d. В packages/ai/src/providers/xai/images.ts исключить accessToken, authToken из JSON, сохранить apiKey для Bearer, обычные provider options и приоритет явного body. Фильтрация двух дополнительных токенов — усиление по ревью. Без правок тестов. Запуски у координатора.
