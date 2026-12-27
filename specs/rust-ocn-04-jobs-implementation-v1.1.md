# OCN04-JOBS v1.1 · Дополнение к реализации OJ03

Остальные требования [брифа v1.0](rust-ocn-04-jobs-implementation-v1.0.md) сохранены. Путь прежний, cli/src. В TUI on и coding GET /api/session должен фильтровать сохранённые отношения до limit, совместно с действующими фильтрами, с прежними order, авторизацией, ошибками и формой {data:[SessionInfo...],cursor:{...}}.

- ?limit=200&order=desc&parentID=ROOT возвращает только непосредственных детей ROOT, без самой ROOT и внуков.
- parentID=CHILD возвращает непосредственных детей CHILD.
- parentID=null возвращает только корневые Session без родителя.
- Без parentID нет ограничений по родителю. Для неизвестного допустимого ID или родителя без детей вернуть 200 с пустым data.
- Отношения одинаково работают после restart.

Основания — закреплённые schema/src/session.ts ListFilter, core/src/session/store.ts и client/test/promise.test.ts для parentID=null. Не расширять приёмку на pagination, cursors, всю сортировку, archived/subpath, все ошибки session.list или /api/shell.
