import { act } from "react"
import { createRoot } from "react-dom/client"
import { MemoryRouter, Route, Routes, useNavigate } from "react-router-dom"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { isChunkLoadError } from "../../lib/chunkLoadError"
import ErrorBoundary from "./ErrorBoundary"

function Broken({ error }) {
  throw error
}

function Healthy() {
  const navigate = useNavigate()
  return <button onClick={() => navigate("/other")}>healthy</button>
}

describe("ErrorBoundary", () => {
  let container
  let root
  let reload

  beforeEach(() => {
    globalThis.IS_REACT_ACT_ENVIRONMENT = true
    container = document.createElement("div")
    document.body.appendChild(container)
    root = createRoot(container)
    reload = vi.fn()
    vi.spyOn(console, "error").mockImplementation(() => {})
    vi.stubGlobal("location", { ...window.location, pathname: "/page", reload })
    window.sessionStorage.clear()
  })

  afterEach(() => {
    act(() => root.unmount())
    container.remove()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
    delete globalThis.IS_REACT_ACT_ENVIRONMENT
  })

  const render = (error, path = "/page") =>
    act(() =>
      root.render(
        <MemoryRouter initialEntries={[path]}>
          <ErrorBoundary>
            <Routes>
              <Route path="/page" element={<Broken error={error} />} />
              <Route path="/other" element={<Healthy />} />
            </Routes>
          </ErrorBoundary>
        </MemoryRouter>,
      ),
    )

  it("shows a recovery message instead of a blank screen", () => {
    render(new Error("boom"))

    const alert = container.querySelector("[role='alert']")
    expect(alert.textContent).toContain("This page ran into a problem")
    expect(alert.textContent).toContain("Reload page")
    expect(alert.textContent).toContain("Go back")
    expect(reload).not.toHaveBeenCalled()
  })

  it("reloads once when a deploy removed the page's code, then stops", () => {
    const stale = new TypeError("Failed to fetch dynamically imported module: /assets/Page-abc.js")
    render(stale)
    expect(reload).toHaveBeenCalledTimes(1)

    act(() => root.unmount())
    root = createRoot(container)
    render(stale)
    expect(reload).toHaveBeenCalledTimes(1)
    expect(container.textContent).toContain("A new version of the app is available")
  })

  it("recognizes every browser's wording for a failed page import", () => {
    expect(isChunkLoadError(new TypeError("Failed to fetch dynamically imported module: x"))).toBe(true)
    expect(isChunkLoadError(new TypeError("error loading dynamically imported module: x"))).toBe(true)
    expect(isChunkLoadError(new TypeError("Importing a module script failed."))).toBe(true)
    expect(isChunkLoadError(new Error("Cannot read properties of undefined"))).toBe(false)
  })

  it("clears the error when the user navigates to another page", () => {
    act(() =>
      root.render(
        <MemoryRouter initialEntries={["/other"]}>
          <ErrorBoundary>
            <Routes>
              <Route path="/page" element={<Broken error={new Error("boom")} />} />
              <Route path="/other" element={<Healthy />} />
            </Routes>
          </ErrorBoundary>
        </MemoryRouter>,
      ),
    )
    expect(container.textContent).toContain("healthy")
  })
})
