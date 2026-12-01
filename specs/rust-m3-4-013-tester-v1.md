# 4-013 / M3.12.r03, проверка карты, v1.0

Сначала вернуть план. PI-R01–04 проверяют полноту семейств, конкретность public case, применение фактических актов к точному профилю и отсутствие преждевременной общей приёмки.

Обязательные ID и public keys: codemode core/codemode; mcp-guidance core/mcp-guidance; reference-guidance core/reference-guidance; skill-guidance core/skill-guidance; discovery core/instructions; builtins core/date и core/environment; entries api/<key>. Число семейств семь. У динамического registry не перечислять все возможные значения. Каждый leaf имеет target/revision/platform/profile, taskID/caseID, publicSetup, expectedObservable, contract/reference attestation, observationReferences, candidateEvidence, status, gap и owner/dependencies.

Убедиться, что конкретный producer публичным входом формирует фрагмент первичного запроса, provenance связан с версией. Source-only не принимается за наблюдение. M0.46 и 4-004 receipts относятся только к четырём выбранным категориям и их примерам; наличие entry/discovery с таким же текстом не подменяет другой источник. Для новых families нужны отдельные runtime witnesses. Synthetic history и соседние chronology/epoch/replay не включены. Не принимать общий r03 при открытом листе.

Для карты достаточно проверки переданных public receipts и attestations. Без чтения production или implementation, новых runtime запусков и edits. Если доказательства недостаточны, вернуть точные family/case и недостающий факт. Будущие тесты настоящих producers получают отдельные публичные брифы.
