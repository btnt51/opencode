# Тестирование 6-015 v1.0

Сначала отправить план. Только tests/ внутри каталога результата. Разрешены публичные reference.json, manifest.json.gz и вызов CLI. Не читать генератор, исходные материалы или файлы по ссылкам. Проверить на копиях потерю package root, pin, сценария, аспекта, witness или группы, неверные версию, SHA и ложное повышение K-only до N. Команду `python3 -m unittest discover -s tests -p 'test_*.py' -v` запускает координатор.

## Публичный контракт 6-015 / M5.14.r000 v1.0

Каталог результата `specs/evidence/rust-m5/6-015/`. Эталон reference.json SHA-256 `3dbbedeefe0c21445b3d7fd7994cc6b37f1cc0fd0fb388218dadb6dd23ea84e2`. Проверяется только публикация manifest.json.gz. Она не доказывает выполнение задач Rust.

**L01.** Ровно следующие ключи верхнего уровня

```text
schema_version task baseline profile inputs scenarios entrypoints exports
packages lanes pins witnesses groups operations exclusions counts
```

Версия 1, task M5.14.r000. baseline {revision,package,version} фиксирует исходники @opencode-ai/plugin 1.18.31 на e51fc3232e41bfaa73e7d324f0d40112337b04a0. profile {bun,undici,ref,scope} ограничен historical-lock-only с Bun 1.3.14 и undici 7.26.0. На V2/2.3.2 наблюдения не переносятся.

**L02.** 35 сценариев с буквальными ID (21 hook, 2 option, 7 entrypoint, 5 tool). Семь экспортов учитываются отдельно. Четыре направления SDK (in-process tuple), auth (регистрация), TUI (отмена и повторное освобождение), shell (интерполяция, cwd, nothrow). AFT 0.66.0 и Magic Context 0.49.68 используют root package/dist/index.js. Проверяются точные архивы, файлы и обнаружение aft-status и ctx-status без утверждения о выполнении команд. Экспорт AFT ./server отличается от root. Единственное исключение direnv относится к V2.

**L03.** 41 группа {id,fixture_id,template,operation_ids}. ID равен M5.14.r.<fixture_id>.<template>. Буквальный ID сценария получает entrypoint для entrypoint, hooks-options для hook и option, tools-bunshell для tool. С lane:NAME использовать auth-sdk для SDK и auth, entrypoint для TUI, tools-bunshell для shell. Для package:NAME@VERSION использовать entrypoint.

146 операций {id,group_id,kind,disposition,refs,witness_ids}. ID равен group_id + "#" + kind. У каждого сценария normal и три аспекта errors, order, dispose. Ещё четыре lane и две package-entrypoint. Normal, lane и package-entrypoint получают execute. Среди аспектов 26 N дают execute, 77 K-only дают contract-only, два not-applicable дают excluded.

**L04.** 130 inputs {id,path,sha256}, id=path. Ссылки {input_id,pointer,sha256} используют SHA-256 канонической записи, включая документ целиком при пустом pointer. Scenarios {id,category,refs}. Entrypoints, exports, 20 witnesses, lanes и exclusions имеют {id,refs}. Packages {id,name,version,command,root_path,root_sha256,archive_sha256,refs}. Pins {id,kind,path,bytes,sha256,refs} с единственной ссылкой, id=input_id+"#"+pointer, bytes=null при отсутствии. 539 bound-file (включая контейнеры тестов), два package-archive и два plugin-file. Counts по размерам всех массивов. Проверить точные поля и связи, record_hashes и field_hashes. Пять дополнительных полей эталона не входят в массивы.

**L05.** Из каталога результата дважды вызвать `python3 generate.py --output ABS_PATH` с разными временными файлами. Выход 0, побайтовое совпадение с публикацией. JSON UTF-8, компактный, ключи отсортированы, без ASCII escaping и неконечных чисел. Один LF в конце документа, без LF при хешировании записей. Списки уникальны и отсортированы по ID, ссылки по (input_id,pointer). Gzip level 9, mtime 0, без filename.
