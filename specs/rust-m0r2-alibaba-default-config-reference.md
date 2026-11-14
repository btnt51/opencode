# Alibaba — one default configured-chat outcome

[Текущаяприёмка](rust-m0r2-alibaba-default-config-qualification.json),
[карточка](evidence/rust-m0r2-alibaba-default-config/case1.json).
Case ALD-DEFAULT-CHAT represents, without execution:
`Alibaba.configure({ region: "ap-southeast-1" }).model("qwen3.8-max")`.

| Expecteddescriptorfield | K source contract |
| --- | --- |
| Provider | alibaba |
| SuppliedmodelID | qwen3.8-max |
| API/route | chat / alibaba-chat |
| baseURL | https://dashscope-intl.aliyuncs.com/compatible-mode/v1 |
| Declaredpath | /chat/completions |

Регион заданвходом, не является defaultregion. Выбран model configured-object,
не другой top-level Settings-based overload. ЦепочкаALD-P1–P7 с exactsource identities
связывает location/host,defaultchat alias,endpointpatch иmodeldescriptor.
Rawsource/testbodies hash-only. Existingtests толькоКexpectations, незапускались;
не всеихinputsсовпадаютсэтимcase. Креденшелы/envнеисследовались, HTTP/serialization/
catalogavailability/Coreprecedence не приняты. N полностьюunobserved.

Один leaf: прочиеconfigварианты/42providers/r01template/M032остаютсянезавершены.
После gates допустим лишьM032Open→Partial; M0принятых30/65,matrix968/1/969 неизменны.
