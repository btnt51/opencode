# M0.29 — флаг plugin list builtin

Принято на попытке **1/14**: **1 параметр / 3 варианта / 5 входов / 25 измерений**.
[Акт](rust-m0r1-option-plugin-list-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-plugin-list-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-plugin-list-parameters/review1.json).

Новых запусков Original нет. В исходном inventory barevalid и baretrue имеют
разные IDs с одинаковым argv; они используют один принятый L04-02 capture.
Оmitted по умолчанию false, --builtin true, --builtin=false и --no-builtin false:
последние формы доказаны закреплённым Effect parser/boolean decoder, не новым
буквальным прогоном. Default/false/negated проходят одну false ветку обработчика.

В когерентном принятом L04 settled builtin-only fixture false печатает
No plugins found+LF, true — таблицу ID/VERSION/SOURCE с88builtin строками,
отсортированными IDs и version «-». Оба фактических вызова exit0/stderrпуст,
без timeout/outputlimit. Счёт88 относится только к этому fixture. Shared service,
catalogue/configuration/discovery preparation выполняется при любом значении;
флаг меняет видимость server builtin rows, не служит activation switch или
доказательством исполнения plugin/tool/provider capabilities. Условное TUI-target
duplicate suppression и hex revision shortening сохранены по источникам;
в L04 нет configured TUI collision. Другие принятые configured/cold-settled
наблюдения подтверждают отдельные rows с shortened Git revision.

Пять объявленных config paths L04 не изменились до/после. Это не universal
read-only/no-network/no-cache утверждение. Повторно использован исторический
L04/shared cleanup и аудит355generations/3051paths/310independentlyobserved,
с45sampling misses; sampling nonexhaustive, нового OS audit нет. Raw producer
unproven сохранён под итоговым принятым v14 outer act/27tests/CLEAR review.

C01 и C02 cold/settled пары сохранены: cold list и cold list --builtin дают
пустой вывод с exit0 и functional.complete=false при configured plugin;
после readiness inventory полный в их принятом scope. Builtin не заставляет
generation становиться ready и не исправляет cold-empty поведение.

Ровно1запись: **952→953 принято / 17→16 открыто / всего969**.
Остаток M0.29 — **13 параметров / 45 вариантов и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen inventory76/250, прежние акты/бюджеты и M4 сохранены.
Далее **M0.29.r04.plugin-remove-parameters** —1package/3варианта/4входа,
затем прочие параметры группыf, два профиля и полнота M0.29.
Порядок M0→M2→M3→M4 сохраняется.
