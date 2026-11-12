# M0.23 — service reference profiles

**M0.23 принят; итоговое ревью CLEAR.** Связаны прежние принятые STATE/SERVICE/LIFECYCLE-v1.5 и новые дочерние результаты:

- a: три dispatch-вызова, точные потоки/exit и сохранение owned state;
- b: шесть genuine compiled channels, восемь live-сценариев, sharing/collision/restart/stop;
- c: authenticated legacy404 replacement, config-parent EACCES/recovery, detached source-child dependency failure.

[Qualification](rust-m0r1-service-residual-qualification.json) сохраняет точные границы каждого прежнего профиля; прежние поля не запускались повторно. Сценарии не суммируются как независимые функции или процент переноса.

Сверка16 service cells: bare-dispatch был принят в a, теперь добавлены семь остальных handler references и channel profile. Семь исходных параметров остаются missing под M0.29; исходные IDs/operations/input_variants и accepted-use refs сохранены. Матрица817/152, whole commands0. Это reference Original; Native/platform/global/whole-command parity не заявлена.

Следующая родительская задача — M0.24. Весь M0 остаётся открытым до приёмки всех65 задач; порядок M0→M2→M3→M4 сохраняется.
