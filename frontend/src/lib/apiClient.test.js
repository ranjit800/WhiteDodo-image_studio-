import { afterEach, describe, expect, it, vi } from "vitest"
import {
  AUTH_UNAUTHORIZED_EVENT,
  ApiError,
  apiBlob,
  apiDownload,
  apiEventStream,
  apiGet,
  apiJson,
} from "./apiClient"

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe("apiClient network errors", () => {
  it("normalizes fetch connection failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")))

    await expect(apiGet("/api/health")).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "network_unavailable",
      message: "Backend connection is unavailable.",
    })
  })

  it("keeps structured backend failures distinct from connection failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: "A generation run is already active for this Work Lot." }),
      { status: 409, headers: { "Content-Type": "application/json" } },
    )))

    await expect(apiGet("/api/test")).rejects.toEqual(expect.any(ApiError))
    await expect(apiGet("/api/test")).rejects.toMatchObject({
      status: 409,
      code: undefined,
    })
  })

  it("announces an expired session after the first unauthorized response", async () => {
    const listener = vi.fn()
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, listener)
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: "Authentication is required." }),
      { status: 401, headers: { "Content-Type": "application/json" } },
    )))

    await expect(apiGet("/api/projects")).rejects.toMatchObject({ status: 401 })

    expect(listener).toHaveBeenCalledOnce()
    window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, listener)
  })
})

describe("apiBlob", () => {
  it("loads binary responses with credentials and forwards request options", async () => {
    const body = new Blob(["image"], { type: "image/png" })
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      blob: vi.fn().mockResolvedValue(body),
    })
    const controller = new AbortController()
    vi.stubGlobal("fetch", fetchMock)

    await expect(apiBlob("/api/source.png", { signal: controller.signal })).resolves.toEqual(body)
    expect(fetchMock).toHaveBeenCalledWith("/api/source.png", {
      credentials: "include",
      signal: controller.signal,
    })
  })

  it("normalizes binary HTTP and network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ detail: "Image is unavailable." }),
      { status: 404, headers: { "Content-Type": "application/json" } },
    )))
    await expect(apiBlob("/api/missing.png")).rejects.toMatchObject({
      name: "ApiError",
      status: 404,
      message: "Image is unavailable.",
    })

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")))
    await expect(apiBlob("/api/source.png")).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "network_unavailable",
    })
  })

  it("retries transient image failures before returning the blob", async () => {
    const body = new Blob(["image"], { type: "image/jpeg" })
    const fetchMock = vi.fn()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce({
        ok: true,
        blob: vi.fn().mockResolvedValue(body),
      })
    vi.stubGlobal("fetch", fetchMock)

    await expect(apiBlob("/api/source.jpg", {
      retries: 1,
      retryDelayMs: 0,
    })).resolves.toEqual(body)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})

describe("apiDownload", () => {
  const saveSpies = () => {
    const saved = []
    vi.stubGlobal("URL", Object.assign(Object.create(URL), {
      createObjectURL: vi.fn((blob) => {
        saved.push(blob)
        return "blob:download"
      }),
      revokeObjectURL: vi.fn(),
    }))
    const names = []
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function click() {
      names.push(this.download)
    })
    return { saved, names }
  }
  const zipResponse = (chunks, headers = {}) => new Response(
    new ReadableStream({
      start(controller) {
        chunks.forEach((chunk) => controller.enqueue(new TextEncoder().encode(chunk)))
        controller.close()
      },
    }),
    {
      status: 200,
      headers: {
        "Content-Type": "application/zip",
        "Content-Disposition": 'attachment; filename="SKU-1.zip"',
        ...headers,
      },
    },
  )

  it("reports the bytes received while it downloads, then saves the file", async () => {
    const { saved, names } = saveSpies()
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(zipResponse(["abc", "defgh"])))
    const onProgress = vi.fn()

    await apiDownload("/api/work-lots/lot-1/download", "fallback.zip", { onProgress })

    expect(onProgress.mock.calls).toEqual([[3, null], [8, null]])
    expect(names).toEqual(["SKU-1.zip"])
    expect(saved[0].size).toBe(8)
    expect(saved[0].type).toBe("application/zip")
  })

  it("passes the total size when the server sends one", async () => {
    saveSpies()
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(zipResponse(["abcd"], { "Content-Length": "4" })))
    const onProgress = vi.fn()

    await apiDownload("/api/file", "file.zip", { onProgress })

    expect(onProgress).toHaveBeenCalledWith(4, 4)
  })

  it("still saves the file when no progress callback is given", async () => {
    const { saved, names } = saveSpies()
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(zipResponse(["abc"], {
      "Content-Disposition": "",
    })))

    await apiDownload("/api/file", "fallback.zip")

    expect(names).toEqual(["fallback.zip"])
    expect(saved[0].size).toBe(3)
  })

  const savedNameFor = async (disposition) => {
    const { names } = saveSpies()
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(zipResponse(["abc"], {
      "Content-Disposition": disposition,
    })))
    await apiDownload("/api/file", "fallback.zip")
    return names[0]
  }

  it("keeps the spaces in a name", async () => {
    expect(await savedNameFor('attachment; filename="1000345100585-Uncharted purple.zip"'))
      .toBe("1000345100585-Uncharted purple.zip")
  })

  it("saves under the exact name when the header carries one", async () => {
    expect(await savedNameFor(
      "attachment; filename=\"1084554066862-YN_44.zip\"; filename*=UTF-8''1084554066862-YN%E2%80%9444.zip",
    )).toBe("1084554066862-YN—44.zip")
  })

  it("falls back to the plain name when the exact one can't be read", async () => {
    expect(await savedNameFor("attachment; filename=\"plain.zip\"; filename*=UTF-8''broken%E2.zip"))
      .toBe("plain.zip")
  })
})

describe("apiClient robustness", () => {
  const json = (body, status = 200) => new Response(
    body === undefined ? null : JSON.stringify(body),
    { status, headers: { "Content-Type": "application/json" } },
  )

  it("treats a cut-off success body as an error, and an empty one as no data", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response('{"skus": [', { status: 200 })))
    await expect(apiJson("/api/x", { body: {} })).rejects.toMatchObject({
      name: "ApiError",
      code: "invalid_response",
    })
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 204 })))
    await expect(apiJson("/api/x", { method: "DELETE" })).resolves.toBeNull()
  })

  it("gives up on a request that hangs", async () => {
    vi.stubGlobal("fetch", vi.fn((_url, { signal }) => new Promise((_resolve, reject) => {
      signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))
    })))
    await expect(apiJson("/api/slow", { body: {}, timeoutMs: 20 })).rejects.toMatchObject({
      code: "timeout",
      status: 0,
    })
  })

  it("still lets the caller abort without it counting as a timeout", async () => {
    vi.stubGlobal("fetch", vi.fn((_url, { signal }) => new Promise((_resolve, reject) => {
      signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")))
    })))
    const controller = new AbortController()
    const request = apiGet("/api/poll", { signal: controller.signal })
    controller.abort()
    await expect(request).rejects.toMatchObject({ name: "AbortError" })
  })

  it("retries a read through a gateway hiccup, but never repeats a write", async () => {
    const reads = vi.fn()
      .mockResolvedValueOnce(json({ detail: "Bad gateway" }, 502))
      .mockResolvedValueOnce(json({ ok: true }))
    vi.stubGlobal("fetch", reads)
    await expect(apiGet("/api/workspace", { retryDelayMs: 0 })).resolves.toEqual({ ok: true })
    expect(reads).toHaveBeenCalledTimes(2)

    const writes = vi.fn().mockResolvedValue(json({ detail: "Bad gateway" }, 502))
    vi.stubGlobal("fetch", writes)
    await expect(apiJson("/api/submit", { body: {} })).rejects.toMatchObject({ status: 502 })
    expect(writes).toHaveBeenCalledOnce()
  })

  it("hands a queued download or stream back as its background operation", async () => {
    const operation = { id: "op-1", status: "queued" }
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ok: true, operation }, 202)))
    await expect(apiDownload("/api/work-lots/lot/download")).resolves.toEqual({ ok: true, operation })

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ok: true, operation }, 202)))
    const events = []
    for await (const event of apiEventStream("/api/work-lots/lot/source-images/variants")) {
      events.push(event)
    }
    expect(events).toEqual([{ type: "operation", operation }])
  })
})
