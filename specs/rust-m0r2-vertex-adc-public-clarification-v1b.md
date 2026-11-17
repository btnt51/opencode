# Public clarification v1b — ADC03

Oracle неизменён. Headers.Headers — публичная строковая запись.

```ts
if (outcome._tag === "Success") {
  const headers = Object.fromEntries(Object.entries(outcome.success))
}
```

Обычный объект headers сохраняется как evidence и сравнивается с полным набором
ключей/значений. Не вызывать toJSON, не ограничивать projection выбранными ключами,
не применять casts. Все credential values этого прогона синтетические.
