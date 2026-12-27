import type { Rule } from "@opencode/schema/permission"

// Map each prior occurrence to its counterpart, skipping inserted rules.
// The returned objects belong to the replacement array, even for deep copies.
export function copiedAgentRules(before: readonly Rule[], after: readonly Rule[]) {
  const copied: Rule[] = []
  for (const rule of after) {
    const prior = before[copied.length]
    if (!prior) break
    if (rule.action === prior.action && rule.resource === prior.resource && rule.effect === prior.effect) copied.push(rule)
  }
  return copied.length === before.length ? copied : undefined
}

function wildcardAllow(rule: Rule) {
  return rule.action === "*" && rule.resource === "*" && rule.effect === "allow"
}

export function composeAgentPermissions(input: {
  before: readonly Rule[]
  after: readonly Rule[]
  directories: readonly Rule[]
  replaced: boolean
}, anchor?: Rule | null): { rules: Rule[]; inherited: boolean } {
  const rules = input.after.slice()
  if (!input.directories.length) return { rules, inherited: false }

  const copied = input.replaced || anchor === undefined ? copiedAgentRules(input.before, rules) : undefined
  if (input.replaced && !copied) return { rules, inherited: false }

  // The bridge tracks the original rule, including edits to its effect. For
  // snapshots, a later allow after the inherited reads is an explicit override.
  const original = anchor === undefined ? copied?.find(wildcardAllow) ?? rules[0] : anchor
  const wildcard = original && wildcardAllow(original) ? rules.indexOf(original) : -1
  rules.splice(wildcard + 1, 0, ...input.directories)
  return { rules, inherited: true }
}
