using Workerd = import "/workerd/workerd.capnp";

const config :Workerd.Config = (
  services = [
    (name = "main", worker = (
      modules = [(name = "worker.mjs", esModule = embed "worker.mjs")],
      compatibilityDate = "2026-07-15",
      compatibilityFlags = ["nodejs_compat"],
      bindings = [
        (name = "PROMISE", durableObjectNamespace = "PromiseCase"),
        (name = "EFFECT", durableObjectNamespace = "EffectCase"),
        (name = "LAYER", durableObjectNamespace = "LayerCase"),
        (name = "SERVER", durableObjectNamespace = "ServerCase"),
        (name = "PASSWORD", text = "workerd-owned-secret")
      ],
      durableObjectNamespaces = [
        (className = "PromiseCase", uniqueKey = "m056r03-promise-v1", enableSql = true),
        (className = "EffectCase", uniqueKey = "m056r03-effect-v1", enableSql = true),
        (className = "LayerCase", uniqueKey = "m056r03-layer-v1", enableSql = true),
        (className = "ServerCase", uniqueKey = "m056r03-server-v1", enableSql = true)
      ],
      durableObjectStorage = (inMemory = void)
    ))
  ],
  sockets = [(name = "http", address = "127.0.0.1:8878", http = (), service = "main")],
  logging = (structuredLogging = true)
);
