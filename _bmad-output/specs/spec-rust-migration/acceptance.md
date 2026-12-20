# Приёмка и сохранённые обязательства

## Матрица возможностей

| Возможность | Владельцы | Решающий наблюдаемый результат |
| --- | --- | --- |
| CAP-1 | M6.13–15 | Существующие web/TUI/Electron и unchanged TUI plugins выполняют обязательные действия на Rust |
| CAP-2 | M2, M3 | Prompt→tool→answer→reopen; весь Session/Instructions/compaction/recovery corpus |
| CAP-3 | M1 readiness, M5.08–14/.22, M6.14/.16–19 | Тот же plugin/embedding исходник; сохранены editors, reentry, scope/finalizers и runtime-specific поведение |
| CAP-4 | M0.31–34, M5.01–07 | Настройки, каталог, авторизация и результат, ошибка и очистка по [выбранным подключениям](../epic-6/scope.md). Для M5.05–07 сохранены только акты перечней |
| CAP-5 | M4 | Реальное изменение проекта; отказ доступа; bash crash/timeout/cancel и следующий успешный запрос тому же агенту |
| CAP-6 | M0.38–43, M6 | Реальные существующие consumers проходят wire/service/CLI/terminal корпус |
| CAP-7 | M0.49–52, M7 | Backup/import→новые Rust записи→reverse export→TS readback без потерь |
| CAP-8 | M0.57–60, M4–M6 | `/goal` complete/blocked, Telegram/proxy и negative network policy случаи |
| CAP-9 | M0.36/.61–63, M8 | Установленный Rust package работает на целевых tuple, проходит numeric gates и rollback; M8.13 выполнена отдельно |
| CAP-10 | Все этапы | Нет обязательного непокрытого ID; каждый статус и попытка подтверждены в своём объёме |

## Инварианты, которые нельзя потерять при реализации

**Session.** Durable enqueue предшествует wake; delivery потребляет inbox и
создаёт visible message в одной транзакции. User/synthetic retry с тем же
Session/type/ID сохраняет первую admission, cross-Session/type конфликтует.
Control conflicts отдельны. Queue/steer, compaction priority до move и pending
cancel/update сохраняются. Один stream соответствует Physical Attempt; generic
pre-output retry не расходует ещё один logical Step. History перечитывается
перед continuation; новый user input/batch сбрасывает allowance по baseline.

Process-global Session-ID coordinator coalesces один drain, разные Sessions
могут исполняться параллельно; runner/model/tools/permissions и instance selection
остаются Location-scoped. Claims — recovery markers: terminal/user interrupt
снимают их, shutdown/death сохраняют; managed restart учитывает durable limits.
Known idle/unowned interrupt — no-op, unknown Session — public error. Clustering,
fencing и exactly-once этим не доказываются.

**Instructions/compaction.** Built-ins/discovery/guidance/entries, state/blobs/hashes
и frozen chronological updates сохраняются; unavailable source удерживает прошлое
значение. Compaction двигает epoch, move сохраняет, committed revert очищает;
fork принимает новейшие parent values при раннем message cutoff. Последняя
зарегистрированная native strategy выигрывает; Core сохраняет retry/accounting/
overflow/checkpoint ownership. Controls/jobs и event replay проверяются отдельно.

**Bridge/SDK.** Functions, AI SDK streams, AbortSignal и Effect resources остаются
в JS за generation/instance handles. Framing/IDs/errors/bytes, bounded payload,
backpressure, cancellation/deadlines и console stderr не нарушают протокол.
Синхронные editors не подменяются произвольным JSON patch. Нельзя держать DB lock
при ожидании reentrant callback; cleanup/finalizers должны завершаться. Падение
host инвалидирует handles и даёт явный отказ, а не бесконечный retry. Native
C ABI/Node-API и Workerd Wasm/adapters — выбранные направления ADR с ещё открытой
runtime qualification; subprocess/HTTP не доказывает same-process compatibility.

**Tools/security.** Раздельные OS pipes и process group bash обязательны; stdout
и stderr вычитываются без взаимной блокировки, сохраняются exit/signal/timeout/
cancel и связанный tool result. Trusted execution не является sandbox. Permission
allow не отменяет deny policy. При запрошенной недоступной изоляции shell/local
MCP отказывают без silent fallback. Files/symlinks, host/port/DNS/proxy/relay, env,
resource/output bounds и cleanup проверяются на своих настоящих границах.
PTY/LSP/formatter/raw JS не объявляются покрытыми shell sandbox автоматически.

**Данные/поставка.** Один writer/recovery owner, отдельные developer data profiles,
known-schema validation, сохранение IDs/relations/events/inbox/instructions/jobs/
plugins/credentials/permissions и WAL-consistent backup обязательны. Нельзя
повторять destructive migrations на user DB или одновременно восстанавливать
реальные execution на копии и оригинале. До новых записей возможна исходная БД;
после них нужен reverse export и настоящий TS readback. Установленная поставка
содержит Bun/host/TUI/assets/native dependencies, не зависит от checkout; platform
CI должен быть исполнен. TS backend удаляется отдельной завершающей работой.

**Согласованные отличия CLI.** M6.12 сохраняет RUN09: полное JSON завершение
`step_start/text/step_finish`, provider failure — `step_start/error`; MODELS06:
полный отсортированный catalog после инициализации без private endpoint discovery.
Эти известные Original дефекты не превращаются в target success.

## Каких доказательств достаточно

Для каждого обязательного случая записать ID, expected outcome, baseline/version,
точную ссылку, К/Н, applicability и остаток. Документация/код/ожидаемый тест — К;
фактические эффекты, concurrency/order, restart, cleanup, consumers, platforms и
performance требуют Н. Уже принятое подходящее Н переиспользуется; новый Original
запуск отвечает только на конкретный недоказанный вопрос. Source reading, manifest
и подготовленный checker сами по себе не являются runtime PASS.

Для Rust требуется фактическая проверка на установленном эталоне. Normalization
допустима только для заранее разрешённых нестабильных значений; нельзя скрывать
порядок, ошибки или число Attempts. Неизменённые plugins/clients и реальный
TS readback новых записей не заменяются исходниками. Неподдержанный обязательный
случай остаётся открытым, даже если соседние прошли.

## Проверки кандидата

- Rust из `rust/`: fmt, locked/offline all-target check и Clippy `-D warnings`,
  workspace tests, release build и относящиеся публичные e2e.
- Bun canonical lint/typecheck: `bun run check` из корня; host — `bun typecheck`
  из `rust/bridge-host`. Package runtime tests запускаются из соответствующих
  package directories, без прямого `tsc`.
- После public Protocol/Server HttpApi change — штатные Client generation и
  generated checks из `packages/client`; generated files вручную не редактируются.
- Deterministic providers обязательны; live smoke отдельный. Для OpenRouter
  выбирается самая дешёвая пригодная модель по каталогу на момент запуска;
  историческое имя/цена не фиксирует будущий выбор. Ключи не логируются.
- При отсутствии model/platform/CI доступа результат записывается как непроверенный,
  а не успешный. Измеряются все процессы, включая Bun; численные gates фиксируются
  заранее M0.62, а не подгоняются после измерения.

## Завершение задачи и всего переноса

Для изменения поведения: paired briefs → implementation/test ownership и свежий
public tester → обязательные проверки → independent review → акт и scoped commit.
Один логический результат имеет один общий бюджет14; первый failed gate завершает
попытку, повтор требует следующего номера. Пауза сохраняет reservation; смена
агента/ветки/brief не обнуляет счётчик. После двух неудачных исправлений проводится
root/contract recheck. На14/14 без приёмки — stop/exhausted, не попытка15.

M0 завершён только при принятии всех M0.01–64 и M0.65 с обязательным К/Н coverage.
Полный перенос завершён только после всех обязательных M0–M8 результатов,
реальных consumer/plugin/data/platform/performance gates, переключения и отдельной
M8.13. Принятый текстовый MVP, число тестов, документов или коммитов этого не заменяет.
