# Публичная приёмка 5-003, версия 1

Один случай `invalid-utf8`. Временный проект вне репозитория, свежая БД, явно разрешённый read и локальный провайдер. Runtime-пути и permission config предоставляет координатор. Перед записью предоставить план. Можно переиспользовать публичные тестовые fixtures в `rust/e2e/tests/epic5-directory`.

- **ENC01**. Fixture `cases/invalid.txt` содержит ровно `41 FF 42 0A`. Вызов `read({"path":"cases/invalid.txt","offset":1,"limit":10})` публикует `isError:false` и `output` со значениями `type:"text-page"`, `content:"A�B"`, `mime:"text/plain"`, `offset:1`, `truncated:false`, без поля `next`. Точный текст `Read file cases/invalid.txt, lines 1-1\n1: A�B` без завершающего LF.
- **ENC02**. Результат и call ID совпадают в событии, публичной истории и втором запросе модели. Модель возвращает `FILE_DONE`. Ожидается два запроса. Снимок fixture и исходные байты сохраняются.
- **ENC03**. Сохранять наблюдения до assertions, сохранять первичную ошибку, а сбой фиксации при успешном сценарии считать failure. Публичный close успешен, exit 0 в пределах десяти секунд, провайдер и каналы закрыты.

Статическая AST-проверка разрешена. Native и Original запускает координатор. Новый тест `test_native_invalid_utf8_read.py` под `rust/e2e/tests/epic5-directory`.
