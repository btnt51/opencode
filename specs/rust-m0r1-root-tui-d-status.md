# M0.03.d — standalone TUI lifecycle принят

ROOTD01–03, briefs v1.0.0; pinned reference baseline
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Полный runtime gate и итоговое read-only ревью CLEAR;
профиль принят. Это source/local development runtime на Linux arm64/glibc.
Rust parity и родитель M0.03 остаются открытыми.

| Случай | Проверяемый результат |
| --- | --- |
| D01 | --standalone при остановленном managed service: настоящий Home, normal quit0; service status остаётся stopped |
| D02 | --standalone рядом с owned managed sentinel: отдельный сервер, настоящий Home, normal quit0; sentinel URL/PID/version local и health сохраняются |
| ROOTD03 | Обе private генерации видны во время Home и прекращаются после quit; public stop0 останавливает sentinel; status stopped, endpoint недоступен, owned root удалён |

Private URL/password намеренно не ищутся. Тестер использует только public CLI/HTTP/PTY;
координатор отдельно непрерывно наблюдает OS поколения по PID/start identity,
цепочке родителей и owned cwd. Exit code daemon не придумывается; zombie/absence
не выдаются за наблюдённый exit0. Клиенты должны завершаться0 без сигналов,
timeout и fallback. Кадры120×30 содержат Ask anything…, commands и полный cwd.

## Доказательства и проверки

- Полный corpus: **8/8 за381.038с**, включая прежние A/B/C.
- Канонический Bun check: **35/35 за3.377с**; AST/diff check PASS.
- D01 startup30.042с, shutdown0.668с; D02 startup30.001с, shutdown0.672с.
- Private generations перешли в nonrunning **Z** через0.724с и0.727с
  от quit-request. Это наблюдение zombie, не доказательство reap/daemon exit0.
- Sentinel отсутствовал через0.006с после опубликованного stop-result.
- Frozen hashes, baseline tracked cleanliness, полный набор observations и
  удаление owned root подтверждены coordinator audit.
- Static и финальное runtime/archive ревью CLEAR.

[Qualification](rust-m0r1-root-tui-d-qualification.json) хранит gate отдельно
от producer pending/final_accepted:false. [Публичный архив](evidence/rust-m0r1-root-tui-d/public-observations.tar.gz)
(47 members) и [manifest](evidence/rust-m0r1-root-tui-d/manifest.json) связывают frozen inputs,
полные public case records, HTTP bodies, кадры, milestones, OS witness и coordinator audit.
Private streams не публикуются. Публичные bytes проверяются по синтетическим
credential values/patterns; redactions.json фиксирует дополнительные замены, если они нужны.
[D01 frame](evidence/rust-m0r1-root-tui-d/D01-frame.txt),
[D02 frame](evidence/rust-m0r1-root-tui-d/D02-frame.txt).

Первый прогон r1 завершился FAIL: sandbox запрещал socket() с EPERM, включая
прежние A/B/C проверки. Длительность65.815с; failures7/errors4. Результат и
source hash сохранены. R2 запускает тот же test source с разрешённым localhost;
это повтор с другим правом исполнения, не исправление продукта или критериев.

Настроенный source-dev runtime переиспользует точные CLI bunfig/tsconfig и
package-local aliases B/packages/cli/node_modules из принятого B-профиля.
Конфиги установлены до preflight. Source status без явного preload и --version
проверяются до серверов: stopped и opencode vlocal, exit0/empty stderr.
Baseline tracked tree и frozen test/brief hashes должны оставаться неизменны.

## Повтор

Из continuation-worktree/rust/e2e:

```sh
python3 -B -m unittest discover -s tests/cli-root-tui -p 'test_*.py' -v
```

ROOT_TUI_COMMAND_JSON, ROOT_TUI_SOURCE_RUNTIME_JSON,
ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON, ROOT_TUI_DEV_A/B (для C-регрессии),
ROOT_TUI_ARTIFACT_DIR и PYTHONPATH задаются по operation/source-runtime в архиве.
Требуется разрешённый localhost. Внешний observer запускается до tests; оба
coordinator scripts включены в архив. Startup90с, quit10с, public stop90с;
внешнее прекращение private generations проверяется в10с от quit-request,
sentinel — в10с от публикации результата stop. Fallback не устанавливает успех.
Модели/ключи провайдеров/установленный сервис не используются.

Следующий дочерний результат — M0.03.e: явные ошибки подключения. Конечные
случаи фиксируются обоими brief до исполнения. Остальные root flags,
version/runtime profiles и session/continue/prompt остаются открытыми.
