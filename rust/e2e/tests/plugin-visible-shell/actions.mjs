import process from "node:process"
import { expect } from "@playwright/test"

export async function run(page, fixture) {
  const observations = []
  const groups = []
  const sourceURL = page.url()
  const control = (name) => page.getByRole("button", { name: `PE ${name}`, exact: true })
  const state = page.getByTestId("pe-visible-state")
  const marker = page.getByTestId("pe-visible-marker")
  const readState = async () => JSON.parse((await state.textContent()) ?? "{}")
  const observe = async (key, value) => {
    observations.push({ key, value })
    await page.evaluate((completed) => {
      let output = document.querySelector("[data-testid='pe-visible-phase']")
      if (!output) {
        output = document.createElement("output")
        output.setAttribute("data-testid", "pe-visible-phase")
        document.body.append(output)
      }
      output.textContent = completed
    }, key)
  }
  const ready = async () => {
    await expect(page.getByTestId("pe-visible-fixture")).toBeVisible()
    await expect(page.getByRole("textbox", { name: "Prompt", exact: true })).toBeVisible()
    await expect.poll(async () => (await readState()).sessionID).toBe(fixture.sourceID)
    await expect.poll(async () => (await readState()).routedSessionID).toBe(fixture.sourceID)
    await observe("ready.session", { sessionID: (await readState()).sessionID })
  }
  const reset = async () => {
    await page.goto(sourceURL)
    await ready()
  }

  await page.setViewportSize({ width: 1440, height: 900 })
  await ready()

  const scenarios = {
    panel: async () => {
      await control("layout open").click()
      await expect(page.getByRole("tab", { name: "PE panel", exact: true })).toBeVisible()
      await expect(page.getByText("PE panel body", { exact: true })).toBeVisible()
      await expect.poll(async () => (await readState()).panel).toBe("visible")
      await observe("layout.open", await readState())

      await control("layout hide").click()
      await expect.poll(async () => (await readState()).panel).toBe("active")
      await expect.poll(async () => (await readState()).sideOpened).toBe(false)
      await expect.poll(async () => (await readState()).panelTabs).toContain("main")
      await expect(page.getByText("PE panel body", { exact: true })).toBeHidden()
      await observe("layout.hide", await readState())

      await control("layout open").click()
      await expect(page.getByRole("tab", { name: "PE panel", exact: true })).toHaveAttribute("aria-selected", "true")
      await expect(page.getByText("PE panel body", { exact: true })).toBeVisible()
      await expect.poll(async () => (await readState()).panel).toBe("visible")

      await control("side resize").click()
      await expect.poll(async () => (await readState()).sideWidth).toBe(360)
      await observe("layout.side.resize", await readState())
      await control("scroll set").click()
      await expect.poll(async () => (await readState()).scroll).toEqual({ x: 2, y: 30 })
      await observe("layout.scroll", await readState())
      await control("side toggle").click()
      await expect.poll(async () => (await readState()).sideOpened).toBe(false)
      await observe("layout.side.toggle", await readState())
      await control("side toggle").click()
      await expect.poll(async () => (await readState()).sideOpened).toBe(true)

      await control("layout close").click()
      await expect.poll(async () => (await readState()).panel).toBe("closed")
      await observe("layout.close", await readState())
      await control("layout toggle").click()
      await expect.poll(async () => (await readState()).panel).toBe("visible")
      await expect(page.getByRole("tab", { name: "PE panel", exact: true })).toBeVisible()
      await control("layout toggle").click()
      await expect.poll(async () => (await readState()).panel).toBe("closed")
      await observe("layout.toggle-open-close", await readState())
    },
    tabs: async () => {
      await control("tab open A").click()
      await control("tab open B").click()
      await expect(page.locator("[data-titlebar-tab-title]")).toContainText([
        fixture.expected?.sourceTitle ?? "Uncommitted changes inquiry",
        fixture.expected?.targetTitle ?? "Example Game: sample jump movement & sample physics analysis",
      ])
      await observe("tabs.open-A-B", (await readState()).tabs)

      await control("tab focus B").click()
      await expect(page).toHaveURL(new RegExp(`/session/${fixture.targetID}$`))
      await expect.poll(async () => (await readState()).tabs.find((tab) => tab.id === fixture.targetID)?.active).toBe(true)
      await control("tab move B to 0").click()
      await expect.poll(async () => (await readState()).tabs.slice(0, 2).map((tab) => tab.id)).toEqual([
        fixture.targetID,
        fixture.sourceID,
      ])
      await observe("tabs.move-B-to-zero", (await readState()).tabs)

      await control("tab close B").click()
      await expect.poll(async () => (await readState()).tabs.some((tab) => tab.id === fixture.targetID)).toBe(false)
      await observe("tabs.close-B", (await readState()).tabs)
      await expect(page.locator("[data-titlebar-tab-title]")).toContainText(
        fixture.expected?.sourceTitle ?? "Uncommitted changes inquiry",
      )

      const beforeMissing = (await readState()).tabs
      await control("tab focus missing").click()
      await control("tab move missing").click()
      await control("tab close missing").click()
      await expect.poll(async () => (await readState()).tabs).toEqual(beforeMissing)
      await observe("tabs.missing-ids-no-op", await readState())
    },
    menu: async () => {
      await control("inspect panel menu").click()
      const items = (await readState()).panelMenu
      expect(items).toEqual([...items].sort((a, b) => a.order - b.order))
      expect(items).toContainEqual(expect.objectContaining({ id: "open", title: "PE panel", menu: "session.panel" }))
      await control("run panel menu item").click()
      await expect(page.getByRole("tab", { name: "PE panel", exact: true })).toBeVisible()
      await expect(page.getByText("PE panel body", { exact: true })).toBeVisible()
      await observe("menu.opens-panel", await readState())
    },
    settings: async () => {
      await control("open settings general").click()
      await expect(page.getByTestId("settings-screen")).toBeVisible()
      await observe("layout.settings", await page.getByTestId("settings-screen").getAttribute("data-testid"))
    },
    draft: async () => {
      await control("open draft").click()
      const prompt = page.getByRole("textbox", { name: "Prompt", exact: true })
      await expect(prompt).toHaveText("PE unsent draft")
      await expect.poll(() => prompt.textContent()).toBe("PE unsent draft")
      await expect(page).toHaveURL(/\/new-session(?:\?|$)/)
      await observe("layout.draft", { prompt: await prompt.textContent(), route: page.url() })
    },
    picker: async () => {
      const fileListings = []
      const controlledList = async (route) => {
        const url = new URL(route.request().url())
        if (url.searchParams.get("path") !== "C:/OpenCode" || url.searchParams.get("location[directory]") !== fixture.directory) {
          await route.fallback()
          return
        }
        fileListings.push({ path: url.searchParams.get("path"), directory: url.searchParams.get("location[directory]") })
        await route.fulfill({
          json: {
            location: {
              directory: fixture.directory,
              project: { id: fixture.project.id, directory: fixture.directory, canonical: fixture.directory },
            },
            data: [{ path: "./", type: "directory", ignored: false }],
          },
        })
      }
      await page.route(/\/api\/fs\/list(?:\?.*)?$/, controlledList)
      try {
        await control("choose project").click()
        const dialog = page.getByRole("dialog", { name: "PE choose project", exact: true })
        await expect(dialog).toBeVisible()
        const rootListing = page.waitForRequest((request) => {
          const url = new URL(request.url())
          return url.pathname === "/api/fs/list" && url.searchParams.get("path") === "C:/OpenCode"
        })
        await dialog
          .getByRole("navigation", { name: "Folder path", exact: true })
          .getByRole("button", { name: "OpenCode", exact: true })
          .click()
        const listing = new URL((await rootListing).url())
        await expect.poll(() => fileListings.length).toBe(1)
        expect(listing.searchParams.get("location[directory]")).toBe(fixture.directory)
        const directoryItem = dialog.getByRole("treeitem", { name: "SmokeProject", exact: true })
        await expect(directoryItem).toBeVisible()
        await directoryItem.click()
        await expect(directoryItem).toHaveAttribute("aria-selected", "true")
        const selectFolder = dialog.getByRole("button", { name: "Select folder", exact: true })
        await expect(selectFolder).toBeEnabled()
        await selectFolder.click()
        await expect(dialog).toBeHidden()
        await expect(page.getByRole("textbox", { name: "Prompt", exact: true })).toBeVisible()
        await expect(page).toHaveURL(/\/new-session(?:\?|$)/)
        const projectLabel = page.getByText(fixture.project.name, { exact: false }).first()
        const labelVisible = await projectLabel.isVisible().catch(() => false)
        await observe("layout.project", { directory: fixture.directory, fileListings, projectLabelVisible: labelVisible, route: page.url() })
      } finally {
        await page.unroute(/\/api\/fs\/list(?:\?.*)?$/, controlledList)
      }
    },
    actions: async () => {
      await control("run command").click()
      await expect(marker).toHaveText("command:PE mark")
      await expect.poll(async () => (await readState()).commandResult).toBe(true)
      await expect.poll(async () => (await readState()).commandCalls).toBe(1)
      await observe("commands.run", { marker: await marker.textContent(), state: await readState() })
      await control("run missing command").click()
      await expect.poll(async () => (await readState()).commandResult).toBe(false)
      await expect.poll(async () => (await readState()).commandCalls).toBe(1)
      await expect(marker).toHaveText("command:PE mark")
      await observe("commands.run-missing", await readState())
      await control("open matched link").click()
      await expect(marker).toHaveText("link:pe-visible://fixture")
      await expect.poll(async () => (await readState()).linkResult).toBe(true)
      await expect.poll(async () => (await readState()).linkCalls).toBe(1)
      await observe("links.open-matched", { marker: await marker.textContent(), state: await readState() })
      await control("open missing link").click()
      await expect.poll(async () => (await readState()).linkCalls).toBe(1)
      await observe("links.open-missing", await readState())
    },
    attention: async () => {
      await control("attention notify").click()
      await expect.poll(async () => (await readState()).attentionResults.length).toBe(2)
      const results = (await readState()).attentionResults
      for (const [index, notice] of results.entries()) {
        expect(typeof notice.notification).toBe("boolean")
        expect(typeof notice.sound).toBe("boolean")
        expect(notice.sound).toBe(false)
        expect(notice.notification).toBe(false)
        observations.push({ key: `attention.${index === 0 ? "first" : "second"}`, value: notice })
      }
      await observe("attention.same-key-suppression", { first: results[0], second: results[1] })
    },
    embeds: async () => {
      await control("capture missing embed").click()
      await expect.poll(async () => (await readState()).embedResult).toBe("undefined")
      await observe("embeds.capture-missing", (await readState()).embedResult)
    },
  }

  const selected = process.env.PE_ONLY ? process.env.PE_ONLY.split(",").map((item) => item.trim()) : Object.keys(scenarios)
  const unknown = selected.filter((name) => !Object.hasOwn(scenarios, name))
  if (unknown.length) throw new Error(`Unknown PE_ONLY group: ${unknown.join(", ")}`)

  for (const name of selected) {
    try {
      await ready()
      await scenarios[name]()
      groups.push({ name, status: "passed" })
    } catch (cause) {
      const error = cause instanceof Error ? cause.message : String(cause)
      groups.push({ name, status: "failed", error })
      observations.push({ key: `${name}.failure`, error })
    }
    if (selected.at(-1) !== name) {
      try {
        await reset()
      } catch (cause) {
        const error = cause instanceof Error ? cause.message : String(cause)
        groups.push({ name: `${name}.reset`, status: "failed", error })
        observations.push({ key: `${name}.reset.failure`, error })
      }
    }
  }

  const result = { observations, groups }
  if (groups.some((group) => group.status === "failed")) throw new Error(JSON.stringify(result))
  return result
}
