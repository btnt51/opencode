# 4-048 / M3.18.r03 — публичное задание, v1.3

Сначала вернуть план. Только настоящие уведомления Job recovery. JR-R01–05:

1. Создать настоящий background callback через public Job API с Session descriptor. Подтвердить marker/identity; в отдельных случаях заранее зафиксировать completion/error или удерживать работу до смерти owner.
2. Подтвердить exit владельца, запустить новый native server на прежнем профиле.
3. GET /api/session/:sid/inbox возвращает один {id:notificationID,sessionID,time:{created},type:"synthetic",payload:{text,description,metadata},delivery:"steer"}. Для orphan running работа становится cancelled с BODY «Command cancelled because the server restarted». Committed output/error используются буквально. До пользовательского prompt provider requests отсутствуют. Для shell metadata {source:"shell",jobID,shellID,state}, text содержит <shell id="JOB_ID" state="STATE" command="COMMAND">, перевод строки, BODY, перевод строки и </shell>.
4. После обычного prompt message read возвращает ровно один Synthetic с теми же ID/text/description/metadata. Callback не повторился.
5. Несколько реальных рестартов и сбой ack после успешного admission не дублируют собственное pending/delivered notice. Использовать согласованный внешний отказ на фактическом producer. Ошибка admission/ack сохраняет outstanding marker.
6. При живом владельце запуск HTTP reader оставляет callback running и не создаёт уведомления.

Shell descriptor инертен. Временный профиль, локальная конечная работа, контролируемый loopback provider. Public opencode_rust::job API, unchanged client.experimental.job.list (дополнительное чтение). Вывод тестов через публичные observation и receipts. Пути rust/cli/tests/ и rust/e2e/tests/m3-job-restart/, из worktree rust/. Общее API записи synthetic и произвольная матрица конфликтов входят в отдельную историю.

JR-R03. Если обычный поиск достоверно установил отсутствие Session, обработчик подтверждает marker без notice: исчез получатель. При отказе чтения/записи, неизвестном результате lookup или конфликте с чужим input marker остаётся; чужие данные сохраняются. Ожидать реальный retry, включая случай, в котором собственное notice уже доставлено до снятия отказа ack.

Штатный producer двухстадийный: runtime.start(input, held_work), затем runtime.background(&started.id), сохранить выдаваемый notification_id. Для terminal lane только после durable background receipt освободить callback, получить wait/get и независимый durable readback outcome, SIGKILL/reap owner до нового сервера. Для running lane подтвердить свежий heartbeat удерживаемого callback и durable marker до SIGKILL. Завершить процессы/снять fault до удаления временного каталога, включая error paths.

Пользовательская доставка не задаёт фиксированное число model steps: steered notice и очередной user могут потребовать отдельные вызовы. После обычного prompt подтвердить коррелированное успешное завершение и полный session.awaitIdle. Сверить ровно одно видимое Synthetic с notificationID и один User с ID admission, отсутствие обоих в pending, отсутствие повторного callback. До prompt model requests=0. После idle записать фактическое N и последовательность model-visible content; после restart число N и история неизменны. Повтор прежнего текста в context следующего step сам по себе не дублирует durable message. До delivery выполнить ещё один restart под ack fault и подтвердить то же одно pending notice, затем отдельно проверить delivered reconciliation.
