# Публичный контракт M5.03.r.zai-chat.reasoning-continuation v1.0

6-003.zai-chat.reasoning-continuation. Повтор без правок.

**ZR01.** Кандидат 2e340bc7e3, прежние публичные API и loopback fixtures, явные generate.

**ZR02.** Сохранить исходные профили в общем наборе reasoning.

**ZR03.** Повторить text/tools. Проверить полное reasoning через from_events, фактические объекты .message в следующих запросах, точные тела включая reasoning_content:"" и контроль явного requireReasoning=false. Без автоматического цикла или реального облака.

**ZR04.** Из rust/cli. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH. Записать результаты отдельно. Сохранить сроки, сокрытие секретов и очистку.

    cargo test --release --locked --offline --test zai_chat_text --test zai_chat_tools --test openai_chat_reasoning_continuation
    python3 tests/test_zai_chat_product.py -v
