# Публичная проверка протоколов · v1.0

Сначала план, затем точные labeled assertions. Читать только
публичный manifest и decode, hashOnly проверять как байты.

- PR01: 220 идентификаторов из 20 протоколов × 11 facets.
  19 native, один bridge, отдельные 2 aliases и 3 variants.
- PR02: точная проекция всех ячеек, 57 known/163 conditional,
  105 direct/85 inherited/19 transport/11 delegated.
- PR03: 11 selected ячеек из трёх протоколов и 209 остатков.
  Chat даёт 6 ячеек, Gemini 3, Responses 2.
- PR04: ровно одна selected N, Chat stream.cancel SC01.CANCEL,
  runtime attempt3. Остальные 219 ячеек сохраняют свою область.
- PR05: 43 provider, 23 media, 28 auxiliary, 67 scope IDs,
  118 K evidence entries. Каждый inheritance target существует.
- PR06: принятые попытки 7/1/3/1/1/4 и хеши совпадают,
  новых запусков ноль, статусы родителей остаются false.

Сеть, Original, application imports и изменения тестов не нужны.
