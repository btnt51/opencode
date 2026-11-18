# Descriptor semantics supplement v1b

MS01–06 unchanged. expected.descriptor is a documentary semantic projection, not literal serialized LanguageModel. Bind provider=model.provider, modelID=model.id in schema/options.ts; routeID=model.route.id in route/client.ts/Alibaba declaration; baseURL=model.route.endpoint.baseURL via configure/Endpoint merge; declaredPath=model.route.endpoint.path from Endpoint.path('/chat/completions'). Endpoint merge preserves path while applying baseURL. No request rendering/model serialization/runtime. Preserve v1a redaction and all inputs.
