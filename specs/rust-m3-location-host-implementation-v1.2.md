# M3.11.location-host v1.2

Дополнение к v1.0 и v1.1.

LH-R01/02. Физические A и B остаются на месте. При первом запуске manifest содержит A и aliasB (ссылка на B); создать sB с этим entry. После close удалить временную ссылку и открыть ту же БД с тем же default A и canonical B entry. Обычный prompt sB должен завершиться через модель и сервисы B. Старый режим одной директории сохраняет literal DB anchor.

LH-R02–04. Локальный provider возвращает HTTP 200 text/event-stream. Для обычного текста первый chunk choices[0].delta содержит assistant content с finish_reason:null. Для read аналогичный delta содержит tool_calls с одним уникальным id, name read, arguments строкой JSON {"path":"marker.txt"} и finish_reason:null. Следом один chunk со свободным delta:{} и finish_reason:"stop" либо "tool_calls" соответственно, затем data: [DONE]. Каждая запись SSE оканчивается пустой строкой; usage необязателен. Успех требует lastExecution.status completed и ожидаемого текста. Три permission prompt вызывают по два связанных provider requests каждый: read, затем обычный ответ. Для каждого отдельно сопоставить ID и tool result в истории и следующем контексте. A дважды отдаёт ошибку результата PERMISSION_DENIED, B — только ONLY_B. После release два одновременных resume возвращают HTTP 200/ok:true/result:null со своими id и одним завершённым периодом.

В manifest mode нормализовать directory до загрузки Location-specific services и записи placement. Исправление SSE принадлежит тестеру. Оставить прежнюю проверку legacy alias.
