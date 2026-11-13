# M0.29.r02.Q-connect-error — ошибки подключения auth

Принято на попытке **2/14**; [ревью CLEAR](evidence/rust-m0r1-option-auth-mcp/connect-error-resolution/review2.json). [JSON с источниками и свидетельствами](rust-m0r1-option-auth-mcp-connect-error-resolution.json) покрывает9случаев login/logout/switch × empty/refused/wrongpassword. Frozen source-map/fixtures сохранены.

## Установленная цепочка

ПустойURL попадает в explicitserver-ветку и вызывает ошибку new URL до health-fetch. Generated Promise client оборачивает её как Transport; отказ соединения оборачивается так же. Оба пути дают `Could not reach server at …`. Для пустого URL это source-вывод, не новое наблюдение сетевого запроса.

В этих fixture primary OPENCODE_PASSWORD неверен, а fallback OPENCODE_SERVER_PASSWORD совпадает с сервером. Env.password выбирает присутствующий primary; fallback не используется.

В данном managed process-server неверный пароль даёт пустой401 на process-dispatch, до основного app. Generated client пытается разобрать declared401 какJSON, получает UnsupportedContentType; connectError сообщает несовместимый V2health-response. Реальные E01/E02 записали именно эту диагностику; E03 — reachability. Это не универсальная трактовка401: структурированный JSON Unauthorized обрабатывается иначе.

Auth login/logout/switch печатают intro до createClient и ловят ошибку через handlePromptErrors: ошибка и Failed наstdout,exit1. Старый auth-list печатал ошибку вstderr; его полные потоки не приравниваются к этим командам. N01 подтверждает старый путь error/Failed наstdout как related renderer witness. Последующие auth/remove/activate не вызываются при неуспехе createClient; отсутствие всех startup/network эффектов не утверждается.

| Case ID | Диагностика | Условие |
| --- | --- | --- |
| auth-login-connection-empty-server | Could not reach server at  | empty_url |
| auth-login-connection-refused | Could not reach server at http://127.0.0.1:51035 | refused |
| auth-login-connection-unauthorized | Server at http://127.0.0.1:51036 did not provide a compatible V2 health response | wrong_password |
| auth-logout-connection-empty-server | Could not reach server at  | empty_url |
| auth-logout-connection-refused | Could not reach server at http://127.0.0.1:51075 | refused |
| auth-logout-connection-unauthorized | Server at http://127.0.0.1:51076 did not provide a compatible V2 health response | wrong_password |
| auth-switch-connection-empty-server | Could not reach server at  | empty_url |
| auth-switch-connection-refused | Could not reach server at http://127.0.0.1:51115 | refused |
| auth-switch-connection-unauthorized | Server at http://127.0.0.1:51116 did not provide a compatible V2 health response | wrong_password |

После приёмки остаётся14случаев с runtime-вопросами, только Q-route. Новых Original-запусков0, параметров повышено0,8exactreuse неизменны; M0:28/65. Проверки:9IDs,source/archive hashes,actualE01–E03 и N01 поля, mismatch password conditions без публикации значений, source-vs-observed границы, ревью CONN01–04.

[Механическая сверка](evidence/rust-m0r1-option-auth-mcp/connect-error-resolution/mechanical-check2.json) PASS. Неудачная первая попытка сохранена: читающий скрипт требовал неверности обеих password-переменных; исправлена проверка приоритета, исходные fixture не менялись.
