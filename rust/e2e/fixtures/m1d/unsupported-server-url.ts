export default async (input: unknown) => {
  void (input as Record<string, unknown>).serverUrl
  return { tool: {} }
}
