# Публичная приёмка 5-006, версия 1

Работать в `rust/e2e/tests/native-shell/test_shell.py`. Краткий план перед изменением. Переиспользовать публичный CWD fixture, shell Agent и provider. Координатор предоставляет те же runtime paths и запускает native/Original с `SYNTHETIC_OVERRIDE=parent-value` и `SYNTHETIC_UNSET=parent-present`. Owned temporary project, loopback-only provider.

**ENV01**. Тестовая команда использует только синтетические ключи.

```bash
printf 'parent-override=%s\nparent-unset=%s\n' "$SYNTHETIC_OVERRIDE" "$SYNTHETIC_UNSET"
env -u SYNTHETIC_UNSET SYNTHETIC_OVERRIDE=child-value /bin/sh -c 'printf "child-override=%s\nchild-unset=%s\n" "$SYNTHETIC_OVERRIDE" "${SYNTHETIC_UNSET-absent}"'
printf 'parent-after-override=%s\nparent-after-unset=%s\n' "$SYNTHETIC_OVERRIDE" "$SYNTHETIC_UNSET"
```

Точный stdout, с завершающим LF.

```text
parent-override=parent-value
parent-unset=parent-present
child-override=child-value
child-unset=absent
parent-after-override=parent-value
parent-after-unset=parent-present
```

stderr пуст, exit 0, signal null, timedOut/cancelled/truncated false.

**ENV02**. События вывода, tool result, история и второй запрос модели сохраняют содержимое и call ID. Два запроса и финальный `CASE_DONE`. Снимки fixture до и после совпадают.

**ENV03**. Сохранить фактическое наблюдение до assertions, даже при ранней ошибке. Проверить успешный close с `result:null`, exit 0 за десять секунд, закрытие provider/pipes/readers. Ошибка capture/persist в успешном сценарии означает failure. При первоначальном failure повторно поднять его после cleanup.

AST-only у тестера. Coordinator исполняет одну и ту же команду в native и Original.
