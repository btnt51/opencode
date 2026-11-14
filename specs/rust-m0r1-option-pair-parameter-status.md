# M0.29 — параметр pair URL

Принято на попытке **4/14**: **1 параметр / 3 варианта / 4 входа / 20 измерений**.
[Акт](rust-m0r1-option-pair-parameter-qualification.json),
[публичная проверка PASS](evidence/rust-m0r1-option-pair-parameters/public-validation4.json),
[ревью CLEAR](evidence/rust-m0r1-option-pair-parameters/review4.json).

Новых запусков Original нет. Повторно использованы четыре принятых M0.18 вызова
и принятые parser fixtures. Обычный pair получает managed URLs; override проходит
ensure/password, печатает нормализованный URL и строит Link по origin/connect,
без обращения к advertised destination. Для default это ограничение не заявлено:
он обращается к собственному управляемому серверу. HTTPS .invalid — контракт по
закреплённым исходникам с related наблюдением loopback HTTPS, не буквальный capture.

Пустой URL отклоняется URL validation и выводит «Missing value for flag --url.
Expected an HTTP(S) server URL without credentials, query parameters, or a fragment».
Отсутствующее значение флага даёт «Missing value for flag --url. Expected: string».
Оба случая: pair help в stdout, диагностика в stderr, exit1, до обработчика/service
ensure/password/QR. Это контроль потока, не новое наблюдение глобальной сохранности.
Пустой токен доказан по источникам с related parser evidence; он не равен omission.

Полный stdout, пароль, credential fragment и QR cells не опубликованы. Сохранены
хеши/размеры, structural descriptors и принятые independent printed-Link match
attestations. QR — только presentation: 23×47 относится к захваченным Link, не к
новой длине URL. Декодирование QR не доказано. Исторический occupied-port exit1 —
естественный ensure timeout120s при capture ceiling150s, не отменённый harness;
123.874s — измерение того запуска, не performance guarantee. Cleanup/readbacks
повторно использованы только в scope принятого owned fixture.

Попытки1–2 остановлены при подготовке metadata: optional archive_path и смешение
исходного private размера с public archive SHA. После root recheck версии
проверяются раздельно; исторический manifest сохранён. Попытка3 прошла публичную
проверку, но checker пытался JSON-decode source identity. Попытка4 исправила только
typed reference check, новый runtime не выполнялся. Все три неудачи учтены,
immutable snapshots3/4 сохранены; семь содержательных полей равны по независимой
машинной проверке. Осталось10попыток этого бюджета, он не сброшен.

Применена ровно1запись: **949→950 принято / 20→19 открыто / всего969**.
Остаток M0.29: **16 параметров / 54 варианта и 2 профиля**. Родитель partial;
M0 — **28/65**. Frozen inventory76/250 и прежние акты сохранены.
Далее **M0.29.r04.plugin-add-parameters** —1package/3варианта/4входа,
затем прочие параметры группыf, два профиля и полнота M0.29. Порядок M0→M2→M3→M4.
