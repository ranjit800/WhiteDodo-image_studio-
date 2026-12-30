import { act, useState } from "react"
import { createRoot } from "react-dom/client"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import CollapsesWith from "./CollapsesWith"
import NumberedSection from "./NumberedSection"
import { CollapsibleSectionsContext, useCollapsibleSectionsState } from "./collapsibleSections"

const KEY = "test-sections"

function Counter() {
  const [count, setCount] = useState(0)
  return <button type="button" onClick={() => setCount(count + 1)}>Count {count}</button>
}

function Page({ withProvider = true }) {
  const sections = useCollapsibleSectionsState(KEY)
  const content = (
    <>
      <NumberedSection id="mapping" title="Mapping" description="Map views" actions={<button type="button">Map all</button>}>
        <p>Mapping rows</p>
        <Counter />
      </NumberedSection>
      <CollapsesWith sectionId="mapping"><p>Drive card</p></CollapsesWith>
      <NumberedSection id="qc" title="QC"><p>QC rows</p></NumberedSection>
    </>
  )
  return withProvider
    ? <CollapsibleSectionsContext.Provider value={sections}>{content}</CollapsibleSectionsContext.Provider>
    : content
}

describe("collapsible numbered sections", () => {
  let container
  let root

  beforeEach(() => {
    globalThis.IS_REACT_ACT_ENVIRONMENT = true
    window.localStorage.clear()
    container = document.createElement("div")
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(() => {
    act(() => root.unmount())
    container.remove()
    vi.restoreAllMocks()
    window.localStorage.clear()
    delete globalThis.IS_REACT_ACT_ENVIRONMENT
  })

  const render = (props) => act(() => root.render(<Page {...props} />))
  const toggle = (label) => container.querySelector(`button[aria-label='${label}']`)
  const isShown = (text) => {
    const element = [...container.querySelectorAll("p, button")].find((item) => item.textContent === text)
    return Boolean(element) && !element.closest("[hidden]")
  }

  it("shows no step number, even when one is passed", () => {
    act(() => root.render(<NumberedSection id="composer" number="03" title="Composer"><p>Body</p></NumberedSection>))

    expect(container.textContent).toBe("ComposerBody")
  })

  it("changes nothing without a provider", () => {
    render({ withProvider: false })

    expect(container.querySelector("button[aria-expanded]")).toBeNull()
    expect(isShown("Mapping rows")).toBe(true)
    expect(isShown("Drive card")).toBe(true)
    expect(container.querySelector("[hidden]")).toBeNull()
  })

  it("folds a section's body, actions and its cards away, and opens it again", () => {
    render()
    const button = toggle("Collapse Mapping")
    expect(button.getAttribute("aria-expanded")).toBe("true")
    expect(button.getAttribute("aria-controls")).toBe("mapping-body")

    act(() => button.click())

    expect(toggle("Expand Mapping").getAttribute("aria-expanded")).toBe("false")
    expect(isShown("Mapping rows")).toBe(false)
    expect(isShown("Map all")).toBe(false)
    expect(isShown("Drive card")).toBe(false)
    expect(container.textContent).toContain("Map views")
    expect(isShown("QC rows")).toBe(true)

    act(() => container.querySelector("#mapping h2").click())
    expect(isShown("Mapping rows")).toBe(true)
    expect(isShown("Drive card")).toBe(true)
  })

  it("keeps a collapsed section's content mounted, so nothing is lost", () => {
    render()
    act(() => [...container.querySelectorAll("button")].find((item) => item.textContent === "Count 0").click())

    act(() => toggle("Collapse Mapping").click())
    act(() => toggle("Expand Mapping").click())

    expect(isShown("Count 1")).toBe(true)
  })

  it("remembers collapsed sections in this browser", () => {
    render()
    act(() => toggle("Collapse QC").click())
    expect(JSON.parse(window.localStorage.getItem(KEY))).toEqual(["qc"])

    act(() => root.unmount())
    root = createRoot(container)
    render()

    expect(isShown("QC rows")).toBe(false)
    expect(isShown("Mapping rows")).toBe(true)
  })

  it("opens everything when the browser's storage can't be read or written", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked") })
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked") })
    render()

    expect(isShown("Mapping rows")).toBe(true)
    act(() => toggle("Collapse Mapping").click())
    expect(isShown("Mapping rows")).toBe(false)
  })
})
