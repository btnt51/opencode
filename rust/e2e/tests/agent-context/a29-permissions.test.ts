import { expect, test } from "bun:test"
import { composeAgentPermissions } from "../../../bridge-host/agent-permissions"

const allow = { action: "*", resource: "*", effect: "allow" } as const
const deny = { action: "*", resource: "*", effect: "deny" } as const
const askExternal = { action: "external_directory", resource: "*", effect: "ask" } as const
const denyExternal = { action: "external_directory", resource: "*", effect: "deny" } as const
const reads = [
  { action: "read", resource: "*.env", effect: "ask" },
  { action: "read", resource: "*.env.*", effect: "ask" },
  { action: "read", resource: "*.env.example", effect: "allow" },
] as const
const defaults = [allow, ...reads]
const directories = [
  askExternal,
  { action: "external_directory", resource: "fixture-1/*", effect: "allow" },
  { action: "external_directory", resource: "fixture-2/*", effect: "allow" },
  { action: "external_directory", resource: "fixture-3/*", effect: "allow" },
  { action: "external_directory", resource: "fixture-4/*", effect: "allow" },
] as const

const examples = [
  {
    name: "deep copy of all defaults",
    after: structuredClone(defaults),
    replaced: true,
    rules: [allow, ...directories, ...reads],
    inherited: true,
  },
  {
    name: "deny inserted before the wildcard allow",
    after: [deny, allow, ...reads],
    replaced: false,
    rules: [deny, allow, ...directories, ...reads],
    inherited: true,
  },
  {
    name: "external deny inserted into copied defaults",
    after: structuredClone([allow, denyExternal, ...reads]),
    replaced: true,
    rules: [allow, ...directories, denyExternal, ...reads],
    inherited: true,
  },
  {
    name: "wildcard changed to deny in place",
    after: [deny, ...reads],
    replaced: false,
    rules: [...directories, deny, ...reads],
    inherited: true,
  },
  {
    name: "wildcard changed to deny before appending an explicit allow last",
    after: [deny, ...reads, { ...allow }],
    replaced: false,
    rules: [...directories, deny, ...reads, allow],
    inherited: true,
  },
  {
    name: "two identical explicit asks after the defaults",
    after: [...defaults, { ...askExternal }, { ...askExternal }],
    replaced: false,
    rules: [allow, ...directories, ...reads, askExternal, askExternal],
    inherited: true,
  },
  {
    name: "replacement with just the wildcard allow",
    after: [allow],
    replaced: true,
    rules: [allow],
    inherited: false,
  },
  {
    name: "repeated explicit rules in a replacement",
    after: [denyExternal, askExternal, { ...denyExternal }],
    replaced: true,
    rules: [denyExternal, askExternal, denyExternal],
    inherited: false,
  },
  { name: "empty replacement", after: [], replaced: true, rules: [], inherited: false },
] as const

for (const example of examples) {
  for (const withDirectories of [true, false]) {
    test(`${example.name} ${withDirectories ? "with" : "without"} directory rules`, () => {
      const input = structuredClone({
        before: defaults,
        after: example.after,
        directories: withDirectories ? directories : [],
        replaced: example.replaced,
      })
      const original = structuredClone(input)
      const result = composeAgentPermissions(input)
      expect(input).toStrictEqual(original)
      expect(result).toStrictEqual({
        rules: [...(withDirectories ? example.rules : example.after)],
        inherited: withDirectories && example.inherited,
      })
    })
  }
}

const anchored = [
  {
    name: "original allow follows a prepended deny",
    after: [deny, allow, ...reads],
    anchorIndex: 1,
    rules: [deny, allow, ...directories, ...reads],
  },
  {
    name: "original deny precedes an appended allow",
    after: [deny, ...reads, allow],
    anchorIndex: 0,
    rules: [...directories, deny, ...reads, allow],
  },
  {
    name: "original allow precedes an external deny",
    after: [allow, denyExternal, ...reads],
    anchorIndex: 0,
    rules: [allow, ...directories, denyExternal, ...reads],
  },
  {
    name: "null anchor places directory rules before every explicit rule",
    after: [allow, denyExternal, ...reads],
    anchorIndex: null,
    rules: [...directories, allow, denyExternal, ...reads],
  },
] as const

for (const example of anchored) {
  test(example.name, () => {
    const input = {
      before: structuredClone(example.after),
      after: structuredClone(example.after),
      directories: structuredClone(directories),
      replaced: false,
    }
    const original = structuredClone(input)
    const anchor = example.anchorIndex === null ? null : input.after[example.anchorIndex]
    const result = composeAgentPermissions(input, anchor)
    expect(input).toStrictEqual(original)
    expect(result).toStrictEqual({ rules: [...example.rules], inherited: true })
  })
}
