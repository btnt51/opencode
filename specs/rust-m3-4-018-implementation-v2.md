# 4-018 / M3.11.r01 v2.0

Квалификация Linux ARM64 на принятом кандидате 0546c6127476809bf1734dd8dae9cf76c7828845. SHA256 исполняемого файла 5757ffdfb7b74178aba32bfd421d7ef26e16240c26bbeb7e086a714a389fcde9.

LS-R01/02. test_configured_locations_route_model_and_survive_reopen показывает успешные A→B→A через один сервер с моделями fixture-A/fixture-B/fixture-A и каталогами read/question/read. Повторный create не перемещает сессию; после reopen с canonical B сохраняется B.

LS-R03. test_location_permissions_are_applied_to_their_own_directory показывает два отказа A и успешное чтение ONLY_B из B. ToolPart с PERMISSION_DENIED соответствует сообщению permission.rejected в следующем запросе с тем же tool_call_id. Оба файла сохраняют исходное содержимое.

LS-R04. test_resume_joins_held_request_and_unknown_location_is_rejected даёт один provider request и два одновременно ожидающих resume с собственными ID и успешным завершением. Принятая retained проверка подтверждает общий period.

Повторить существующие пять публичных случаев на frozen binary. Single-directory и correlated-period receipts из принятой задачи переиспользуются. Дополнительные тестовые файлы не требуются.

Доказательство включает чтение сохранённого placement при drain, выбор Location и единственный coordinator по Session ID. Эталон 2.3.2 закреплён в specs/evidence/rust-m3-location-host/reference.json. Дополнительные production правки для 4-018 не требуются.
