export function scalar(input: unknown) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    !("text" in input) ||
    typeof input.text !== "string" ||
    ("pattern" in input && typeof input.pattern !== "string")
  )
    throw new Error("Invalid scalar input")
  const text = input.text
  const pattern = (() => {
    if (!("pattern" in input)) return null
    try {
      return new RegExp(input.pattern as string).test(text) ? "match" : "mismatch"
    } catch {
      return "invalid"
    }
  })()
  const date = new Date(`${text}T00:00:00.000Z`)
  return {
    length: text.length,
    pattern,
    email: /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text),
    uri: URL.canParse(text),
    date: /^\d{4}-\d{2}-\d{2}$/.test(text) && !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === text,
    dateTime: !Number.isNaN(new Date(text).getTime()),
  }
}
