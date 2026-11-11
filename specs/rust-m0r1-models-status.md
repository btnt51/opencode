# M0.17 — конечный reference-профиль models

**Принят конечный reference-профиль; финальное ревью CLEAR.**
MODELS01–05, briefs v1.0.5; четыре CLI-вызова, один независимый
тест: **1/1 PASS за 71.420 с**. Это приёмка наблюдаемого поведения
закреплённого исходного CLI, с отдельной функциональной оценкой standalone.
Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; production/shared helper не менялись.

## Наблюдаемое поведение

- Явный сервер, прогретая пустая Location: exit0, нулевой stdout, пустой stderr.
- Явный сервер, прогретая configured Location: exit0, пустой stderr;
  ровно models-a/alpha, models-a/beta, models-z/omega, каждая с LF.
  Конфигурация задаёт reverse-insertion порядок; CLI сортирует. Выбранный
  default models-z/omega не фильтрует остальные модели.
- Configured standalone обязан присутствовать в reference. Наблюдавшийся
  пустой вывод при exit0 — **FUNCTIONAL FAIL**, а не успешный configured-каталог.
  Допустимый reference-конверт: пусто или ровно три объявленные строки;
  функциональный PASS требует все три. Текущий вердикт: `[{'case': 'STANDALONE', 'reference_requirement': 'MODELS03', 'functional_pass': False, 'target_requirement': 'MODELS06', 'target_owner': 'M6.12', 'target_status': 'open', 'known_source_counterexample_preserved': True}]`.
- Явный owned refused endpoint: exit1/нулевой stdout; после ANSI removal
  логическая диагностика содержит Could not reach server at REFUSED_URL.
  Полные framework traces приватны; ошибочный endpoint не заменяется managed.

До и после calls проверены реальные integration/plugin/catalog/default API.
Полный ModelInfo имеет отдельные providerID/id/modelID; credentials в settings
остаются приватными. Сохранены bootstrap/seeded/catalog bytes, managed PID/URLs,
пустые inventory/active map. Provider requests0: inference не выполнялся.

## MODELS06

**Открыто под M6.12:** Rust CLI `models --standalone` с валидной конфигурацией
всегда возвращает полный отсортированный configured-каталог, без обнаружения
private endpoint/password. Наблюдавшийся пустой source результат сохраняется
контрпримером даже если более поздний source-прогон выдаёт все три модели.
Нативный/полный паритет этой reference-приёмкой не объявляется.

## Проверки и доказательства

Все четыре CLI завершены и reaped без timeout/сигнала. Source preflight/version,
HTTP health и location activation используют объявленные схемы/ограничения.
OSwitness подтвердил managed server, standalone CLI и его private-server child,
затем original nonrunning/rootabsent. Exitcode демонов отдельно не заявляется.
Контрольный listener остановлен, рабочих запросов/потоков не осталось.

Полный Bun35/35 выполнен в этом цикле; AST/globalnames/diff и хеши проверены.
Начальный capture v100-r1 получил все четыре CLI результата, но завершился
ошибкой собственного postcheck str/Path; он не принят. Исправленный capture
v101-r2 завершился полностью с теми же outputs и standalone counterexample.
Ни один initial capture не заменяет независимую приёмку. Независимый v103-r1
прошёл1/1 за72.098с; после добавления фактических private config-снимков
повторён v104-r2 (1/1 за71.185с). После замечаний ревью к exceptional-path
evidence исправлены timeout/HTTP-read/публикация partial streams и повторён
весь тот же профиль v105-r3; R1/R2 сохранены без приёмки, фактического leak не было. Неисполненный первый
черновик теста сохранён отдельно; его ошибки не объявляются дефектами приложения.

[Qualification](rust-m0r1-models-qualification.json),
[manifest](evidence/rust-m0r1-models/manifest.json),
[public archive](evidence/rust-m0r1-models/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-models/matrix-reconciliation.json).
Все original JSON/streams/config приватны и связаны хешами; публикуются отдельные
recursive projections без runtime credential values/Authorization.

Матрица803 accepted/166 missing; все969 ID/original operations/
variants сохранены. Два parameter residuals missing/partial M0.29, wholecommands0.
MODELS06 и RUN09M6.12 открыты. Следующий пункт **M0.18 pair**.
