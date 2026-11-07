export default async (input: unknown) => {
  void (input as Record<string, unknown>).experimental_workspace
  return { tool: {} }
}
