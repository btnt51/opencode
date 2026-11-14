# M0.29 — аргумент plugin add package

Принято на попытке **1/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-plugin-add-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-plugin-add-parameters/public-validation1.json),
[ревью CLEAR](evidence/rust-m0r1-option-plugin-add-parameters/review1.json).

Новых запусков Original нет. Корректный bound package — точный принятый A03-01
из v14: dual server/TUI Git package с закреплённым commit. Принятый вызов exit0
печатает установку и путь global opencode.json; stderr пуст. Создан config
с plugins:[target], остальные шесть объявленных config/marker путей сохранены
или отсутствуют как прежде. Server entrypoint имеет приоритет. Последующие,
отдельные fixture server launch/readiness и marker подтверждают загрузку сервера;
это не автоматическая активация командой add, не TUI activation и не полный
снимок байтов установленного дерева. Изначальная unproven пометка producer
сохранена: capture принят итоговым outer v14 актом,27tests и CLEAR review.

Пропущенный package и исходный ID missing сохраняются раздельно при одинаковом
argv[plugin,add]. Оба дают help stdout, «Missing required argument: package»
в stderr,exit1 и не допускают обработчик. Явная пустая строка допускается
primitive parser, но отклоняется package-domain проверкой npm-package-arg13.0.2:
stdout пуст, логическая ошибка «Error: Plugin target must be an npm registry
package or Git package specifier»,exit1. Npm.add и config mutation не достигаются.
Пустой вариант — К по закреплённому control flow, не новый runtime capture или
глобальное наблюдение no-write/cleanup. Точные stack/path bytes не заявлены.

Повторно использован принятый A03/shared cleanup. Общий исторический аудит:
355generations absent,3051paths absent,310independently observed и45sampling misses;
sampling не исчерпывающий. Новый OS cleanup audit не выполнялся. Source/private
артефакты доступны публичному reader только как opaque identities; source bytes,
encoded code и private traces в публичные проекции не перенесены.

Ровно1запись: **950→951 принято / 19→18 открыто / всего969**.
Остаток M0.29 — **15 параметров / 51 вариант и 2 профиля**. M0 — **28/65**,
родитель partial. Frozen inventory76/250, прежние акты/бюджеты и M4 сохранены.
Далее **M0.29.r04.plugin-check-parameters** —1target/3варианта/4входа,
затем остальные параметры группыf, два профиля и полнота M0.29.
Порядок завершения M0→M2→M3→M4 сохраняется.
