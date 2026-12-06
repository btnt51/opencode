---
status: in-progress
baseline_revision: d6c386f4c373578195d73872b63f6b47326f42ef
context:
  - specs/evidence/rust-m3-codemode/reference.json
---
# 4-013, M3.12.r03.codemode.initial, v1

Рабочая копия продукта rust/target/continuation-worktree. Попытка 1/14. Изменять только rust/cli/src/{main.rs,agent.rs,instructions.rs,mcp.rs,agent/}, при необходимости новый модуль Code Mode, rust/bridge-host/ и необходимые привязки зависимостей моста. Тестами владеет отдельный исполнитель. Сохранить правки других задач.

CM01. Подключить реальный echo из обычного PROJECT/opencode.json: echo, type remote, loopback http://127.0.0.1:PORT/mcp, oauth:false, protocol:legacy, таймауты по 2000, codemode:true. Существующий профиль codemode:false сохраняет прямой вызов. Получать схему и описание сервера. Другие инструменты MCP недоступны.

CM02. Для разрешённых execute и echo_echo первоначальный primary содержит полный каталог в точности по 2.3.2 перед mcp_instructions: заголовок, complete advice, - echo (1 tool), tools.echo.echo({ message: string, }): Promise<unknown>, реальные описания поля и инструмента. Добавить руководство про execute/tools["echo"] перед инструкциями сервера. Учитывать политику none/заключительный шаг и видимость фактически вызываемых инструментов.

CM03. На OpenAI-compatible Chat объявить execute с JSON object parameters, обязательной строкой code, additionalProperties:false; без прямого echo_echo. Два последовательных await tools.echo.echo и return [a,b] через настоящий интерпретатор выполняют два MCP-вызова. Следующий запрос получает массив их фактических текстов под исходным tool_call_id, история сохраняет вызов и результат. Следовать эталону specs/evidence/rust-m3-codemode/reference.json в основном дереве.

CM04. Проверять объединённые правила Session/агента для видимости и исполнения обоих уровней, включая ask/отказ. Запрет внутреннего инструмента исключает его из каталога, принудительные вызовы не достигают сервера. Запрет execute при разрешённом echo оставляет доступным прямой echo_echo и обычные MCP-инструкции. Подтверждённый кодом Original fallback. Прерывание и очистка по действующему контракту.

CM05. Использовать существующий ограниченный интерпретатор packages/codemode через узкий адаптер моста. Rust владеет реальным транспортом и разрешениями. В среде только tools.echo.echo, без extensions/host eval/Function/сети/команд/файлов/импортов/таймеров. Ограничить вычисления и вызовы. Неверный ввод, неизвестный инструмент, ошибки протокола, таймаут и отмена не должны выдавать успешный результат. Не реализовывать общий M5.20.

CM06. Публичные проверки свежей сессии, запретов, fallback, безопасных ошибок, фактического Everything, cleanup и прежнего direct-профиля. Проверить Rust fmt/check/clippy/build/tests и typecheck изменённого моста.

## Уточнение v1.1 • CM02, CM03, CM04, CM05, CM06

Полный блок каталога для тестового SDK-сервера перед mcp_instructions:

```text
# Code Mode

The tools listed below cannot be called directly: they only work as JavaScript inside the `execute` tool. Every other tool you have is a normal tool call: call it directly, never inside `execute`.

The catalog is complete. Do not guess tool names.

## Code Mode tools (call only inside `execute`)

- echo (1 tool)
  - tools.echo.echo({
  /** Message to echo */
  message: string,
}): Promise<unknown> // Return the message unchanged
```

Everything отличается описанием инструмента «Echoes back the input string». Оба сервера действительно возвращают «Echo: » перед сообщением, поэтому CM03 сохраняет ожидания v1. Использовать выданные оператором переменные, тест Everything отдельно запускается через unittest.

CM04/05/06. Проверить DELETE соответствующего MCP session ID после успеха, plain ask reject и прерывания. Во время задержанного вызова дождаться реального HTTP tools/call, затем отправить session.interrupt. Для прерывания вычисления сначала выполнить marker echo, который записывает/возвращает ответ, затем продолжительное вычисление; после ответа отправить session.interrupt. Проверять терминальный interrupted, отсутствие успешного результата и автоматического запроса модели, пустой список pending, окончание в пределах тайм-аута. Проверить не более 16 фактических MCP-вызовов на 17 запрошенных и предел в 65536 байт вывода UTF-8: наблюдаемый отказ либо явно обозначенное ограничение. Для проверок возможностей только безвредные операции и собственные локальные ресурсы.
