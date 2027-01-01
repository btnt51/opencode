# E6-D12 D113 v1.1 · M5.09.r.experimental.generate.decisions.transform-order

Дельта к specs/rust-m5-model-context-d113-tester-v1.0.md. Остальные требования и проверки сохранены.

D113-R2. Добавить к settings apiKey:"fixture", accessToken:"fixture-access", authToken:"fixture-auth" и безобидный параметр. Проверить Bearer fixture, отсутствие обоих токенов и ключей авторизации в JSON, сохранение обычного параметра. Проверить compatibility:{mediaInput:"assets"} с PNG, state:["check","<image-1>"], assets:{"<image-1>":{type:"image",format:"png",data_base64:A}}. В стандартном state файл application/x-fixture с именем a.bin даёт {type:"file",file:{filename:"a.bin",file_data:"data:application/x-fixture;base64,A"}}. Сохранить вероятности 0.2 и 0.3 без нормализации.

Сначала план, без запусков. M4, сервер 127.0.0.1, синтетические данные. Только rust/e2e/tests/model-context/d113*.ts, test_d113.py. Проверки проводит координатор прежними командами.
