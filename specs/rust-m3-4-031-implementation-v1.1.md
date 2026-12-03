# 4-031 v1.1. PI-R01–04

Последовательность и ожидаемые instances как в v1.0. Promise использует публичный retry hook. В setup создать activation и counter; ctx.session.hook("retry", async event => ...) записывает в собственный ctx.location.directory/instance-retry.jsonl с помощью appendFile одну строку JSON с activation, ++counter, literal key alpha/beta, location, sessionID и attempt. Установить event.decision={retry:true,delay:0}. Каждый уникальный prompt получает у локального provider сначала HTTP 503 application/json, x-should-retry:false, body {"error":{"message":"fixture busy"}}, затем успешный plain SSE с квитанцией по этому prompt. На границе awaitIdle проверить completed history для исходного item, один logical step/два physical attempts, два provider-запроса и ровно одну новую hook receipt. Проверять счётчики 1,1,2,3,1,4, идентичность активаций A1/A2, разделение B/alpha и A/beta. Effect сохраняет прошедший сценарий model.request. Для completion достаточно awaitIdle и истории, сетевой event-reader не требуется. Штатно закрыть собственные процессы/соединения.

Пути и команды v1.0 сохраняются.

Promise SDK имеет retry и executeTool, без modelRequest; отдельный API для этого контракта не требуется. Зафиксирован тот же blob Promise facade в кандидате и frozen package tree.
