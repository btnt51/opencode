using Workerd = import "/workerd/workerd.capnp";

const config :Workerd.Config = (
  services = [(name = "probe", worker = (
    modules = [(name = "probe.js", esModule = embed "probe.js")],
    compatibilityDate = "2026-07-15",
    compatibilityFlags = ["nodejs_compat"]
  ))],
  sockets = [(name = "http", address = "127.0.0.1:8877", http = (), service = "probe")]
);
