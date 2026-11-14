# M0.29 — аргумент plugin remove package

Принято на попытке **1/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-plugin-remove-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-plugin-remove-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-plugin-remove-parameters/review1.json).

Новых запусков Original нет. Корректный configuredPluginTarget — точный
fixture-remove@1.0.0 из принятого v14R02. В server opencode.json и TUI cli.json
было по два совпадения: строка и object.package. После remove остался только
fixture-other@1.0.0; четыре совпадения удалены, JSONC comment retained сохранён,
три остальных объявленных пути остались отсутствующими. Exit0,stderrпуст,
stdout называет оба изменённых файла. Raw producer unproven не переписан:
точный capture квалифицирован итоговым v14 outer act/27tests/CLEAR review.

Оmitted/missing — отдельные исходные IDs с argv[plugin,remove]. Оба дают command
help stdout, «Missing required argument: package» в stderr,exit1,дообработчика.
Пустая строка допускается primitive parser; matching — только exact string или
object.package, без npm normalization/installability. В обоих chosen before
configs подтверждено отсутствие empty matches. Поэтому пустой вариант печатает
Plugin "" is not configured+LF,stderrпуст,exit0,без достижения config writer.
Это К по исходникам с related R01 absent-target наблюдением, не новый буквальный
empty capture или универсальная no-write/no-network гарантия.

Повторное удаление R03 возвращает not configured/exit0 при неизменных readbacks;
это другой epoch, не новый repeat двойного R02. Related remoteR09/R10 имеют
другой реальный target m0r1-remote-plugin@^1.0.0 с installed1.1.0. Конфигурация
удаляет target и оставляет sentinel, установленное дерево/cache/markers1.1.0
сохраняются; повтор не меняет config. Исчезновение из inventory подтверждено
после отдельного reload/readback, не приписано автоматическому daemon unload
или cache purge командой remove. R02 не объявлен installed-cache byte snapshot.

Переиспользован исторический owned cleanup v14/remote в их scope; sampling
не исчерпывающий, нового OS audit нет. Конфигурационная операция не объявляется
uninstall пакета. Прежние акты, failure cases и приватные source/operator bytes
не изменены и не перенесены в публичные проекции.

Ровно1запись: **953→954 принято / 16→15 открыто / всего969**.
Остаток M0.29 — **12 параметров / 42 варианта и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen inventory76/250, прочие бюджеты/акты и M4 сохранены.
Далее **M0.29.r04.plugin-update-parameters** —1target/3варианта/4входа,
затем прочие параметры группыf, два профиля и полнота M0.29.
Порядок M0→M2→M3→M4 сохраняется.
