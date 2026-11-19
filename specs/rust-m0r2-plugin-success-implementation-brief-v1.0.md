# Успешные вызовы неизменённых plugin fixtures · реализация v1.0

US01–US06, M0.53.r02, 1-037. Публичный V2 baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, r01 accepted14.

- US01/02: конечная карта всех 5 151 IDs, 2 069 callable facades и
  10 callable objects, сохраняя отдельные типы, aliases и generic roles.
- US03: каждый подтверждённый случай имеет хеш неизменённой фикстуры,
  точный импорт и вызов, публичный ожидаемый ответ и IDs.
- US04: первый запуск — два существующих M1C echo fixtures через
  закреплённые Promise и Effect SDK. Вызов echo с {text:"hi"}
  возвращает тот же JSON. Scope disposal завершает marker с done.
- US05: не расширять observation CLI package management или Rust
  bridge на другой runtime. Не покрытые методы остаются открытыми.
- US06: реальные exit/reap/cleanup и неизменённые байты, независимые
  тесты и review. Родитель остаётся открытым при неполной карте.

Координатор владеет specs/evidence. Тестер владеет вложенным
rust/e2e/tests/plugin-success. Production не меняется.
