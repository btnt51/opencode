# Публичная HTTP-сверка · v1.0

Сначала план. HR01–HR06 проверяются по manifest.decode JSON/Markdown.
HashOnly проверять как байты. Runtime и сеть не нужны.

- HR01: 136 операций, 113 путей. Для каждой exact method/path и оба ID.
- HR02: совпали 105 IDs, явные aliases 21, group fallback 10.
- HR03: точные ссылки на request/parameters/responses и 245 схем.
  Success media: 89 JSON, 44 empty, 2 SSE и 1 binary.
- HR04: четыре raw endpoint, одна typed SSE; обе WS записи сохраняют
  OpenAPI Boolean 200 как metadata. Условный auth действует по source,
  при этом во всех snapshot security пуст.
- HR05: M0C 134 matched/2 OpenAPI-only/2 audit-only/4 non-routes.
  r01–r03 связаны только с выбранным GET /api/info. Остальным нужны
  соответствующие ссылки или явный остаток владельца.
- HR06: все bindings, ноль новых запусков и false parent flags.

Координатор передаёт точную labeled Python-проверку.
