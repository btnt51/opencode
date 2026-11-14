# M0.29 — параметры run

Принято на попытке **4/14**: **15 параметров / 52 варианта / 81 вход**,
все405измерений. [Акт](rust-m0r1-option-run-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-run-parameters/public-validation4.json),
[ревью CLEAR](evidence/rust-m0r1-option-run-parameters/review4.json).

Повторно использованы семь принятых Original run-вызовов и семь provider-запросов.
JSON/FILE/FAILURE сохраняют functionalFAIL при успешной характеристике эталона:
exit0 не доказывает полный JSON lifecycle. RUN09 остаётся открыт в M6.12;
положительный Rust должен выдавать start/text/finish, ошибочный — start/error.
Новые81вход заново не исполнялись; source/related/literal доказательства разделены.

Новая целевая операция одна: run "owned deterministic prompt" --standalone,
без скрытых model/agent/server/title/format/file/permission флагов. Stdin — пустой
закрытый pipe, stdout/stderr раздельные. Реальный private child завершился;
CLI exit0, stdout STREAM_FIRST STREAM_LAST+LF, stderr — наблюдаемый step heading.
В admission и provider input сохранены кавычки вокруг одного argv с пробелами.
Создана одна сессия с одним user и завершённым assistant. Agent/model rooth/local
подтверждены assistant/provider; отсутствующие optional SessionInfo refs не
выдумываются. Один локальный SSE-запрос, usage10/4, внешних платных запросов нет.

До private-вызова управляемый сервис сохранил обе контрольные сессии и был
публично остановлен; после завершения private child открыта та же БД. Полные
exports/messages/inbox прежних сессий и config/runtime файлы сохранены. Сервис
снова остановлен, оба контрольных порта закрыты, временный root удалён.
Независимо подтверждено18из18замеченных процессов nonrunning; sampling не объявлен
исчерпывающим. Служебные seed/start/stop/readback команды не считаются81целевым входом.

Пустой server сохраняется как пустая строка и не включает managed fallback.
Пустые сообщения при пустом stdin отклоняются после подключения, до admission.
Пустой file — существующий cwd-каталог: проверка stat/isFile отклоняет его до
session target; это не native empty-path ENOENT. Повторные текстовые файлы дают
повторные wrappers.100операндов доказаны композицией для13байтового ATTACH_MARKER,
малой свежей истории и context65536; новый буквальный100-file запуск не заявлен.
101операнд отклоняет parser. Thinking/permission flags доказаны как forwarding и
условное поведение, без выдуманных reasoning/tool/permission событий или grants.

Continue/fork используют явный seed epoch J перед историческим FORK, с8typed
records. Ранее исполненный CONTINUE имел другой epoch и остаётся related.
Title обновляется только у нового target при переданном флаге; пустой title
использует formatted-message fallback, пропущенный title не запускает обновление.
Пустой agent сохраняется отдельно, public projection опускает его, execution
выбирает настроенный default; это не stored-default ID и не mini footer поведение.

Попытка1 остановилась на metadata syntax preflight до запуска. Попытка2 сохранила
успешный private runtime, но публичный reader остановился для уточнения границы
разрешённых metadata. Попытка3 получила fresh public PASS и потребовала исправить
единственное decoded поле emptyserver. Попытка4 исправила только metadata/учёт,
без новых целевых запусков. История и immutable snapshots3/4 сохранены.

Применены ровно15записей: **934→949 принято, 35→20 открыто, всего969**.
Остаток M0.29 — **17 параметров / 57 вариантов и 2 профиля**; M0 — **28/65**,
родитель partial. Следующий результат — M0.29.r04.pair-parameters:
1URL-параметр/3варианта/4входа; затем остальные параметры группыf и профили.
Frozen r04inventory76/250 не меняется; полный M0/Rust-паритет ещё открыты.
