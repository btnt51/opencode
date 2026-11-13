# M0.29.c — выбор auth-сервера и метода

Исследование `M0.29.r02.Q-route`, попытка2/14. Baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
[Точные ссылки, hashes и все14case IDs](rust-m0r1-option-auth-mcp-route-resolution.json).

Контракты выбора установлены. Полная приёмка14случаев остаётся открытой:
не хватает совместного наблюдения изменения выбранного профиля и сохранности
остальных профилей. Новых Original-запусков — **0**, принятых параметров — **0**.

## Что установлено

| Вход из frozen case-plan | Выбранный профиль | Источник и применимость |
| --- | --- | --- |
| Connection omitted | Managed V | Help описывает background service; resolve использует managed endpoint; AU-C01 наблюдает V |
| --standalone | Private | Private child со своим endpoint и lease pipe; AU-C02 наблюдает private; I07 подтверждает standalone login и последующий readback |
| --server U --standalone=false | U при окружении V | Явный URL имеет приоритет; AU-C03 наблюдает U и два его credential |
| --server U --no-standalone | U при окружении V | Та же ветвь явного URL; AU-C04 наблюдает U |
| Login method omitted / empty | Managed V, OAuth form | Оба значения проходят sole-method branch; F01/F08 показывают загруженный каталог owned-form с единственным form |

Auth создаёт один client из resolved endpoint; login/removal/activation используют
этот client. Это контракт по коду, не наблюдение отсутствия всех посторонних эффектов.
Existing tests server-connection/auth/standalone проверены как описания ожиданий,
не запускались. Закреплённые help descriptions — документация выбора соединения;
подробный контракт изоляции аккаунтов в просмотренных README не найден.

F01/F08: readiness и integration API реально показали единственный OAuth form,
required string `v`; успешный login добавил один OAuth credential. Проверены
hashes F01 fixture manifest и преобразования четырёх файлов v3 method cases.
`environment:true` добавляет env method к **owned-auth**, не к owned-form;
CLI дополнительно исключает env из connect methods. Изменения путей/портов не
выдаются за наблюдение исполнения производного fixture.

S01 показывает перенос запрошенного credential на первое место без потери членов
и с сохранением owned-other sentinel. Исторический запрошенный ID отличается от
v3 B: применим структурный переход, не равенство литералов. S11 показывает удаление
запрошенного A с сохранением другого credential и sentinel. I07 использует command,
а не form: доказывает самостоятельный private lifecycle/persistence, не точный
исход v3 OAuth form, logout или switch.

AU-C01–04 подтверждают маршруты и read-only preservation; cleanup37/37nonrunning.
M0.24 config-directory cases08/09 тоже являются auth list. Его environment mutation
наблюдения подтверждают selected-account/sentinel поведение, но не полный совместный
U/V/private эффект. Наличие нескольких подходящих отдельных наблюдений не превращает
ненаблюдавшуюся изоляцию при изменении в PASS.

## Конкретный остаток

Для каждой строки ниже нужен before/after выбранного и обоих остальных профилей,
включая env/sentinel, объявленные посторонние файлы, фактический endpoint и cleanup.
Для private требуется readback того же dataset после завершения private child.

| Группа наблюдения | Что должно измениться | Покрываемые варианты |
| --- | --- | --- |
| login-V | Новый owned-form OAuth credential только в V | connection omitted, method omitted/empty |
| login-U | Новый owned-form OAuth credential только в U | explicit-false, negated |
| login-private | Новый owned-form OAuth credential только в private | standalone |
| logout-V | Удалён A только в V | omitted |
| logout-U | Удалён A только в U | explicit-false, negated |
| logout-private | Удалён A только в private | standalone |
| switch-V | B первый среди stored credentials, состав сохранён | omitted |
| switch-U | То же только в U | explicit-false, negated |
| switch-private | То же только в private | standalone |

Это **9 конкретных групп недостающих наблюдений**, покрывающих14case IDs.
False/negated не требуют двух повторов одной доказанной ветви. Method omitted/empty
не требуют повторения form-эффекта после доказанной sole-method selection.
Число9 — план остатка, не число выполненных запусков. Если найдётся применимый
принятый результат, он заменяет соответствующий новый запуск.

Frozen v3, прежние восемь exact-reuse bindings и остальные overlays сохранены.
Следующий шаг — короткий публичный контракт проверки этих эффектов и минимальный
сценарий; общий adapter на72исторических execute не нужен. Матрица остаётся877/92/969,
M0 —28/65. Исследование не закрывает M0.29 или13оставшихся auth-параметров.
