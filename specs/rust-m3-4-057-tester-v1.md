# 4-057 / M3.20.r05 — публичное задание, v1.0

Сначала вернуть план reuse и недостающего Original witness. Использовать настоящий SDK ctx.tool.transform(editor => editor.update("echo", tool => { tool.execute = callback })). Существующий echo input/Tool.Result, только фиксированный token/text.

1. CW-R01. Controlled provider запрашивает echo. Внутри нового callback записать entry и живой blocked heartbeat, ждать owned release с конечным timeout.
2. CW-R02. До kill доказать актуальный blocked, отсутствие release, return witness и committed successful tool result. Координатор фиксирует SIGKILL и exit прежнего owner/bridge tree. При SIGKILL cleanup callback не гарантирован.
3. CW-R03. Открыть тот же профиль новым owner. Проверить единственный исходный пользовательский ввод, сохранность committed history и отсутствие выдуманного результата оборванного вызова. Если provider просит новую попытку, увидеть новый invocation witness, открыть gate, проверить правильный результат и завершение Session. Не требовать сохранения прежнего call ID или exactly-once effects.
4. CW-R04. Job использовать из 4-048 только при совпадающих cut point, process и profile с реальным уведомлением Session. SQLite readback сам по себе недостаточен.
5. CW-R05. Точная форма history и первого recovery primary следует из отдельного Original receipt. Тесты и безопасная fixture в rust/e2e/tests/m3-crash-owned-work/. Штатные launcher, plugin registration и recovery options. Только временные owned files, без shell/произвольных путей или внешней сети.
