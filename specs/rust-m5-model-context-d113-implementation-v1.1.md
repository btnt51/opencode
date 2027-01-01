# E6-D12 D113 v1.1 · M5.09.r.experimental.generate.decisions.transform-order

Дельта к specs/rust-m5-model-context-d113-implementation-v1.0.md. Остальные требования и проверки сохранены.

D113-R2. Добавить к settings apiKey:"fixture", accessToken:"fixture-access", authToken:"fixture-auth" и безобидный параметр. Проверить Bearer fixture, отсутствие обоих токенов и ключей авторизации в JSON, сохранение обычного параметра. Проверить compatibility:{mediaInput:"assets"} с PNG, state:["check","<image-1>"], assets:{"<image-1>":{type:"image",format:"png",data_base64:A}}. В стандартном state файл application/x-fixture с именем a.bin даёт {type:"file",file:{filename:"a.bin",file_data:"data:application/x-fixture;base64,A"}}. Сохранить вероятности 0.2 и 0.3 без нормализации.

К по 0cb1d0f04eade50562487292f53f5146cb07734d. В packages/ai/src/providers/openrouter/decisions.ts исключить accessToken, authToken из JSON, сохранить apiKey для Bearer, обычные provider options и приоритет body. Фильтрация двух дополнительных токенов — усиление по ревью. Допустимы необходимые поправки packages/ai/src/protocols/system-one.ts, packages/core/src/model-resolver.ts. В assets сохранить соответствие именам Original, в state произвольный MIME становится file с filename. Не нормализовать вероятность. Без правок тестов. Запуски у координатора.
