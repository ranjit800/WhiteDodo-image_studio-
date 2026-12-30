import { afterEach, describe, expect, it, vi } from "vitest"
import { copyText, newRequestId } from "./browserSupport"

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

describe("newRequestId", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("uses crypto.randomUUID when the page is a secure context", () => {
    vi.stubGlobal("crypto", { randomUUID: () => "11111111-1111-4111-8111-111111111111" })
    expect(newRequestId()).toBe("11111111-1111-4111-8111-111111111111")
  })

  it("still returns unique v4 ids over plain HTTP, where randomUUID is missing", () => {
    const getRandomValues = vi.fn((bytes) => {
      bytes.forEach((_, index) => { bytes[index] = (index * 37 + 11) % 256 })
      return bytes
    })
    vi.stubGlobal("crypto", { getRandomValues })
    expect(newRequestId()).toMatch(UUID_V4)
    expect(getRandomValues).toHaveBeenCalledTimes(1)
  })

  it("works even without any crypto object", () => {
    vi.stubGlobal("crypto", undefined)
    const ids = new Set(Array.from({ length: 50 }, () => newRequestId()))
    expect(ids.size).toBe(50)
    ids.forEach((id) => expect(id).toMatch(UUID_V4))
  })
})

describe("copyText", () => {
  afterEach(() => vi.unstubAllGlobals())

  it("falls back to the copy command when the Clipboard API is unavailable", async () => {
    vi.stubGlobal("navigator", {})
    document.execCommand = vi.fn(() => true)
    await copyText("prompt text")
    expect(document.execCommand).toHaveBeenCalledWith("copy")
    expect(document.querySelector("textarea")).toBeNull()
  })

  it("reports failure when neither path can copy", async () => {
    vi.stubGlobal("navigator", {})
    document.execCommand = vi.fn(() => false)
    await expect(copyText("x")).rejects.toThrow()
  })
})
