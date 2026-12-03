# M3.11.location-host v1.3
LH-R03. В истории tool result имеет isError:true и output.code PERMISSION_DENIED. В следующем запросе провайдера сообщение с тем же tool_call_id содержит JSON-строку content, которая декодируется в {"error":{"type":"permission.rejected","message":"Permission denied: read"},"content":[]}. Проверить каждое представление. Все остальные условия и команды v1.2 сохраняются.
Путь тестера: rust/e2e/tests/m3-location-host/test_location_host.py.
