# Публичная проверка Legacy plugin provenance · v1.0

PP01–06. Сначала план. Читать публичные манифестные записи и хешировать
opaque entries, затем выполнить точную сверку координатора.

- PP01: legacy commit e51fc3232e41bfaa73e7d324f0d40112337b04a0,
  tree 84d6f72829128f6b2f08fbd0578cd53e96acf3ce,
  docs 3b0a75e90c37527de52ecd3221cf9401e8fce4b2, declared 1.18.31.
- PP02: plugin имеет 7 экспортов: Legacy `.` и `./tool`,
  related TUI `./tui`, V2 `./v2/effect`, `./v2/effect/integration`,
  `./v2/effect/plugin`, `./v2/promise`. Исторические роли сохранены.
- PP03: companion SDK 1.18.31 и `workspace:*`, 3 Legacy и 5 V2.
- PP04: 35 plugin leaves, 18 entrypoint leaves, 9 source bindings.
- PP05: scope tool/dispose для representative fixture, scope r02–r04
  для физического исполнения. Ноль новых runtime.
- PP06: шесть зависимостей, попытки 2/3/2/5/1/1, все хеши, flags false.

Никаких application imports, источников вне public manifest либо runtime.
