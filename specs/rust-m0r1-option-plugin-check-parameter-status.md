# M0.29 — аргумент plugin check target

Принято на попытке **1/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-plugin-check-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-plugin-check-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-plugin-check-parameters/review1.json).

Новых запусков Original нет. Оmitted и missing имеют отдельные исходные IDs
при одинаковом argv[plugin,check], выбирают все eligible package plugins.
Для них принят R02: установленная/offered версия1.0.0, вывод current.
Корректный configuredPluginTarget — точный m0r1-remote-plugin@^1.0.0;
принятый R03 выполняется после публикации offered1.1.0 при installed1.0.0,
поэтому выводит update available. Переход registry и полные HTTP200 responses
связаны с capture IDs. Отличие статуса вызвано разными fixture epochs, не
наличием аргумента. Оба успешных вызова: stderr пуст,exit0,без timeout/fallback.

Пустая строка остаётся Some(""), не становится omitted/default. В fixture нет
empty configured target: сначала service ensure и catalogue listing, затем
exact target matching не находит элементы, stdout пуст, логическая ошибка
«Error: Plugin is not configured: »,exit1. Package status checks и formatting
не достигаются. Это К по закреплённому коду с related K04 unknown-target
наблюдением, не новый буквальный empty capture. Приватные stack/path bytes
не опубликованы; raw producer unproven сохранён под итоговым принятым v14 актом.

В R02/R03 configuration/sentinel/marker/installed state сравнения совпадают
до/после. Check может обращаться к registry и обновлять сведения о статусе;
это не установка/замена версии и не universal no-write/network/cache гарантия.
До empty failure также возможны service/plugin/catalogue эффекты. Исторический
cleanup переиспользован в его owned scope:70process checks,26mandatory actors,
1180paths absent, sampling nonexhaustive; нового OS audit не выполнялось.

Прежняя cold→settled пара сохранена: cold exit0 с пустым inventory имеет
functional.complete=false; settled содержит configured plugin и complete=true.
503 в check/update сохраняет current-status и exit0 — этот reference-исход
не объявляется исправлением или гарантийной обработкой всех item errors.

Ровно1запись: **951→952 принято / 18→17 открыто / всего969**.
Остаток M0.29 — **14 параметров / 48 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen inventory76/250, прежние акты/бюджеты и M4 сохранены.
Далее **M0.29.r04.plugin-list-parameters** —1builtin/3варианта/5входов,
затем прочие параметры группыf, два профиля и полнота M0.29.
Порядок M0→M2→M3→M4 сохраняется.
