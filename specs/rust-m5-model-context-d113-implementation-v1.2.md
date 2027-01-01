# D113 v1.2 · M5.09.r.experimental.generate.decisions.transform-order

D113-R2. Сохранить проверки v1.1. Через Model.Info.compatibility.mediaInput отдельно проверить assets и state.
В assets без коллизий две PNG получают <image-1> и <image-2>. При тексте keep <image-1>, JSON {nested:["<image-2>"]} и instructions check <image-3> две PNG получают <image-4> и <image-5>. Проверить точный порядок state, исходные строки и JSON, соответствующие ключи assets и различные данные изображений.
В state файл {type:"file",mime:"audio/constructor",data:"YWJj"} даёт {type:"input_audio",input_audio:{data:"YWJj",format:"constructor"}}. Контрольный audio/x-wav даёт format wav.
Ответ с usage:{input_tokens:12,output_tokens:3,cost:0.25} и provider_metadata:{openrouter:{model:"override",usage:{custom:7},extra:true}} возвращает переопределения в native.openrouter, сохраняет неперекрытые responseId/provider, верхнеуровневые tokens:{input:12,output:3}, cost:0.25.

Допустимый путь packages/ai/src/protocols/system-one.ts. Собрать занятые ссылки один раз, назначать первые свободные номера линейно. Для audio проверять собственные ключи. Эти две защиты уточняют поведение Original по ревью. Сохранить приоритет metadata по Original.
