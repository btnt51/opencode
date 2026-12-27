// A standalone calendar converter; it never loads the plugin host or SDK.
const input = await Bun.stdin.json()
const formatter = (() => {
  try {
    return new Intl.DateTimeFormat("en-US", {
      timeZone: input.timezone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      era: "short",
    })
  } catch (error) {
    if (error instanceof RangeError) return
    throw error
  }
})()
const result = formatter
  ? input.times.map((time) => {
      const parts = Object.fromEntries(formatter.formatToParts(time).map((part) => [part.type, part.value]))
      const year = parts.era === "BC" ? 1 - Number(parts.year) : Number(parts.year)
      const date = new Date(0)
      date.setUTCFullYear(year, Number(parts.month) - 1, Number(parts.day))
      return {
        date: `${String(year).padStart(4, "0")}-${parts.month}-${parts.day}`,
        ordinal: Math.floor(date.getTime() / 86400000),
      }
    })
  : { invalidTimezone: true }
console.log(JSON.stringify(result))
