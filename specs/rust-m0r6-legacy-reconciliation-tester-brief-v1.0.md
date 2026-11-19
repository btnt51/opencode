# Публичная проверка Legacy ID · v1.0

LR01–06. Сначала план. Использовать только публичные decode entries
из manifest.json и хешировать opaque hashOnly entries. Проверить:

- LR01: 204 строки, из них API 127, plugin 35, import/auth 24,
  entrypoints 18. ID берутся из operations, leaves, contracts, leaves.
- LR02: идентичность контракта по JSON Pointer, область K, каждого
  остатка и владельца M0.54. В 18 entrypoints есть 8 Legacy server,
  4 Legacy SDK, 5 related TUI и 1 Legacy CLI.
- LR03: 61 HTTP ID V2 в отдельном массиве, 15 уникальных package/subpath
  pair, включая 9 V2, 5 Legacy и 1 related TUI. Повторы несут обе ссылки.
- LR04: API schemas 294, constraints 6, hosting 3. Plugin types 22,
  external 26, constraints 6, exports 7. Import/auth discrepancies 5.
  Entrypoint types 74, external 52, constraints 9, exports 15.
  Source-pin entrypoints 5.
- LR05: auth cross-links `provider.auth`, `provider.oauth.authorize`,
  `provider.oauth.callback`, `auth.set`, `auth.remove`.
  Расхождения `share-shorthand-doc`, `sdk-oauth-account-id`,
  `sdk-authorize-inputs`, `sdk-authorize-null`, `sdk-optional-body`.
- LR06: ноль новых runtime и Original, родительские flags false.

Запускать только точную публичную сверку координатора. Сеть, runtime,
application imports и private source исключены из этой проверки.
