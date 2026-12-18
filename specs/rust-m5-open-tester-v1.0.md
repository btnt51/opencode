# Публичный контракт 6-057 / M5.11.r01 v1.0

Повторить существующие публичные проверки без изменения файлов и fixtures.

**PO01. Окружение.** Linux ARM64, предоставленные абсолютные BIN/BUN/HOST и прежние пути фикстур и зависимостей. Собственные изолированные workspace, DB и TMPDIR. Исключить реальные credentials и внешние сервисы. Сохранить проверки SHA входов до и после запуска.

**PO02. Регистрация продукта.** Повторить VcsCallbackTests.test_public_callback_vcs_queries_are_exact_and_read_only с OPENCODE_TEST_VCS_CASES и OPENCODE_TEST_VCS_PLUGIN. После явного открытия плагина GET /api/vcs в SOURCE и SELECTED показывает callback-vcs. Три успешных diff возвращают точные результаты и создают соответствующие callback-записи. Объявление регистрации и действительный вызов обязательны. Сохранить все проверки теста.

**PO03. Два SDK-фасада.** Повторить RpcCorrelationTests.test_promise_and_effect_rpc_responses_remain_correlated. При двух успешных instance.open handles различаются. Зарегистрированные Promise и Effect roundtrip возвращают собственные переданные значения и ожидаемые ревизии с исходными request IDs. Успех требует доступного RPC.

**PO04. Безопасность.** Не менять fixtures и не имитировать регистрацию или ответы. Сохранить проверки области Location, сохранности Git и корреляции. Не читать производство или внутреннее состояние.

**PO05. Запуск и завершение.** Из продуктового rust/e2e с прежними переменными соответствующих принятых тестов

```bash
PYTHONPATH=tests/vcs-callback python3 -m unittest test_vcs_callback -v
PYTHONPATH=tests/rpc-correlation python3 -m unittest test_rpc_correlation -v
```

Сохранить закрытие, exit 0/EOF и удаление реального профиля до внешней уборки. Ошибки направить координатору. Reload, explicit dispose и failed rollback исключены.
