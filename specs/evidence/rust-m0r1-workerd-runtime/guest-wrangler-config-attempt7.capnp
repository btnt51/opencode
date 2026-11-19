using Workerd = import "/workerd/workerd.capnp";

const config :Workerd.Config = (
  services = [
    (name = "main", worker = (
      modules = [
        (name = "guest-worker.js", esModule = embed "guest-worker.js"),
        (name = "08323d12faa7c39f1939b5cb06b3917080bacee0-gpt.txt", text = embed "08323d12faa7c39f1939b5cb06b3917080bacee0-gpt.txt"),
        (name = "1796cc28ea062992e4e0de4d5b26cf81f3a6decb-snapshot.txt", text = embed "1796cc28ea062992e4e0de4d5b26cf81f3a6decb-snapshot.txt"),
        (name = "27e30c4f6d204137dddd5fd27225a454b9b33544-system.txt", text = embed "27e30c4f6d204137dddd5fd27225a454b9b33544-system.txt"),
        (name = "3eb340b3f6f49576de958e9ff19058c63b4e40d9-initialize.txt", text = embed "3eb340b3f6f49576de958e9ff19058c63b4e40d9-initialize.txt"),
        (name = "47f6004c06f4ebf38a58b047e3e22998cfd91719-gpt-astra.txt", text = embed "47f6004c06f4ebf38a58b047e3e22998cfd91719-gpt-astra.txt"),
        (name = "4b684de6ef2fd59b1ed73639afcf09e906bdb04c-patch.txt", text = embed "4b684de6ef2fd59b1ed73639afcf09e906bdb04c-patch.txt"),
        (name = "7cfbe7e1a75bdcedbfcd1b51ab5dea29d07f506f-anthropic.txt", text = embed "7cfbe7e1a75bdcedbfcd1b51ab5dea29d07f506f-anthropic.txt"),
        (name = "8cc5c25ed1098af1d66bf57421a0e802d9bdecd7-goal.txt", text = embed "8cc5c25ed1098af1d66bf57421a0e802d9bdecd7-goal.txt"),
        (name = "8f6018acb7c834a37a297f39b559cc96045c80ee-review.txt", text = embed "8f6018acb7c834a37a297f39b559cc96045c80ee-review.txt"),
        (name = "b8970571cfabe3e6fb68efd9542a9ad297d0541e-trinity.txt", text = embed "b8970571cfabe3e6fb68efd9542a9ad297d0541e-trinity.txt"),
        (name = "c70bd5f8d3d6ba9816510126ba6a2a293704a750-kimi.txt", text = embed "c70bd5f8d3d6ba9816510126ba6a2a293704a750-kimi.txt"),
        (name = "f0741bb88861545bf3fdf94adef9b6bf615cd030-meta.txt", text = embed "f0741bb88861545bf3fdf94adef9b6bf615cd030-meta.txt")
      ],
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
      durableObjectStorage = (localDisk = "owned-sqlite")
    )),
    (name = "owned-sqlite", disk = (path = "/storage", writable = true))
  ],
  sockets = [(name = "http", address = "127.0.0.1:8878", http = (), service = "main")],
  logging = (structuredLogging = true)
);
