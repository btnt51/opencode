# Публичный контракт M5.17.r01 v1.2

Дополнение 6-017 к [заданию v1.1](rust-m5-discovery-tester-v1.1.md). Все прежние D01–D06 и тесты сохраняются с уточнением префикса списка. Новые и изменяемые тесты только в прежнем rust/e2e/tests/skill-discovery/.

**D03.B01.** Координатор предоставляет абсолютный OPENCODE_TEST_BROWSER_SKILL, JSON-объект {id,name,description,path,content}, SHA-256 4d5eaff3777cf2fc19c83097e4a1889077320410b2a7162094b31e13f171d0f8. В чистом профиле GET /api/skill начинает каталог с opencode, report, browser. Объект browser целиком совпадает с образцом. Путь skill://browser/SKILL.md. Проверить SHA-256 UTF-8 content 9d7315546d3dabf13eb0f81d1ee5635814dd6735523a06ca53cf7f7a61498f8a без добавочного LF.

**D03.B02.** Во всех существующих неизменённых профилях источников, fallback, compatibility и project-disable добавить browser в исходный префикс ожидаемых ID. Остальные порядок, победители, содержимое и проверки сохраняются. Не заменять точное сравнение набора проверкой подмножества.

**D03.B03.** Отдельный свежий профиль с явным документом

```json
{"plugins":["-opencode.browser"]}
```

Без пользовательского skill browser каталог его не содержит. Opencode, report и остальные выбранные источники сохраняются.

**D03.B04.** В другом профиле builtin включён. Создать собственный OPENCODE_CONFIG_DIR/skills/browser/SKILL.md

```markdown
---
name: User browser
description: Browser replacement fixture
---
USER_BROWSER
```

Последняя строка заканчивается LF. GET /api/skill содержит ровно один browser на прежнем третьем месте. Name/description, абсолютный path и content USER_BROWSER\n относятся к файлу.

**D03.B05.** Прежние HTTP/auth/cleanup и команда запуска discovery-набора неизменны. Ни браузер, ни его инструменты не запускать. Остальные тесты затрагиваются только там, где явно закреплён полный исходный каталог. Функциональные ожидания PA/RT не ослаблять.
