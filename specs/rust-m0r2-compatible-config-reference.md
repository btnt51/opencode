# Compatible Chat и Responses: конфигурационный эталон

[Два независимых source-профиля](evidence/rust-m0r2-compatible-config/reference1.json),
OC01–06, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.

Оба используют declared ID openai-compatible, но имеют отдельные API и бюджеты.
Chat configure принимает структурный private input, Responses экспортирует Config;
baseURL обязателен в типе, но пустой/пропущенный base проверяется позже на model.
Пустой provider даёт обычную missing-provider Error раньше endpoint guard.
Raw routes не имеют provider/base и отличаются metadata; configured metadata
следует точному правилу Route.with, включая literal provider "undefined".

Chat объявляет OpenAI15, Responses — OpenResponses14. Responses наследует store:false/
encrypted include и HTTP, но не compaction/GPT5 defaults. Settings rest становится
только providerOptions; extra endpoint в direct input уступает выбранному base.
Auth apiKey-only без автоматического environment fallback; credential load не выполнялся.

В Core раздельно описаны key-auth predicate, generic non-AISDK settings filtering,
loading, rewriting и credential projection. Provider injection требует трёх условий;
это не единственный механизм идентичности. Историческое слово native уточнено
без переписывания принятых артефактов и без изменения поведения фильтрации.

[Проверки](evidence/rust-m0r2-compatible-config/checks1.json) — identity/member/bindings;
семантику проверяет независимое ревью. [Акт](rust-m0r2-compatible-config-qualification.json)
содержит отдельные вердикты. Source K only; imports/config/effects/actualenv/credentials/
recordings/network/models/apps/tests не исполнялись. Полные r01/M0.32/runtime открыты.
