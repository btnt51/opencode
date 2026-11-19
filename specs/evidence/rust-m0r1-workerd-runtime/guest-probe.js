export default {
  fetch(request) {
    return new URL(request.url).pathname === "/ready"
      ? new Response("WORKERD_PROBE")
      : new Response("not found", { status: 404 })
  },
}
