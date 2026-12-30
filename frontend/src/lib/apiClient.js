const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ""
export const AUTH_UNAUTHORIZED_EVENT = "sku-platform:unauthorized"
export const SERVICE_LOCKED_EVENT = "sku-platform:service-locked"

export const buildApiUrl = (path) => {
  if (/^https?:\/\//i.test(path)) return path
  // Development should always use Vite's same-origin /api proxy. This avoids
  // accidentally inheriting a production API base URL from the shell and
  // turning local image-editor requests into cross-origin fetches.
  if (import.meta.env.DEV) return path
  return `${API_BASE_URL}${path}`
}

const normalizeDetail = (detail) => {
  if (!detail) return "Backend request failed."
  if (typeof detail === "string") return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item?.msg || item?.message || JSON.stringify(item)).join(" ")
  }
  return detail.message || detail.code || JSON.stringify(detail)
}

export class ApiError extends Error {
  constructor(message, { status, detail, code, cause } = {}) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.detail = detail
    this.code = code
    this.cause = cause
  }
}

// JSON requests give up after this long (uploads have no limit): every endpoint answers
// well within it, and a hung request must not freeze the page.
export const DEFAULT_REQUEST_TIMEOUT_MS = 60_000
const TRANSIENT_STATUSES = [502, 503, 504]

export const parseApiResponse = async (response) => {
  const text = await response.text().catch(() => null)
  let payload = null
  let invalid = false
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      invalid = true
    }
  }

  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined") {
      window.dispatchEvent(new Event(AUTH_UNAUTHORIZED_EVENT))
    }
    // An emergency lockdown answers with 503 + this marker (ordinary 503s - Drive/R2
    // unavailable - don't carry it, so they never trip the lock screen).
    if (
      response.status === 503 &&
      payload?.code === "service_locked" &&
      typeof window !== "undefined"
    ) {
      window.dispatchEvent(new Event(SERVICE_LOCKED_EVENT))
    }
    const message = normalizeDetail(payload?.detail || payload?.message)
    throw new ApiError(message, {
      status: response.status,
      detail: payload?.detail,
      code: payload?.code,
    })
  }
  if (invalid) {
    // A cut-off body (a dropped connection, a proxy timeout page) is not "no data".
    throw new ApiError("The server response was incomplete. Please try again.", {
      status: response.status,
      code: "invalid_response",
    })
  }

  return payload
}

// Aborts when the caller's signal does, or after `timeoutMs`; `timedOut()` tells which.
const requestSignal = (signal, timeoutMs) => {
  if (!timeoutMs) return { signal, timedOut: () => false, done: () => {} }
  const controller = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs)
  const abort = () => controller.abort()
  if (signal?.aborted) controller.abort()
  else signal?.addEventListener("abort", abort, { once: true })
  return {
    signal: controller.signal,
    timedOut: () => timedOut,
    done: () => {
      clearTimeout(timer)
      signal?.removeEventListener("abort", abort)
    },
  }
}

export const apiFetch = async (path, options = {}) => {
  const { timeoutMs, ...fetchOptions } = options
  const body = fetchOptions.body
  const isFormData = body instanceof FormData
  const limit = requestSignal(
    fetchOptions.signal,
    timeoutMs ?? (isFormData ? 0 : DEFAULT_REQUEST_TIMEOUT_MS),
  )
  let response
  try {
    response = await fetch(buildApiUrl(path), {
      ...fetchOptions,
      signal: limit.signal,
      credentials: "include",
      headers: {
        ...(body && !isFormData ? { "Content-Type": "application/json" } : {}),
        ...(fetchOptions.headers || {}),
      },
    })
    return await parseApiResponse(response)
  } catch (error) {
    if (limit.timedOut()) {
      throw new ApiError("The server took too long to answer. Please try again.", {
        status: 0,
        code: "timeout",
        cause: error,
      })
    }
    if (error?.name === "AbortError" || error instanceof ApiError) throw error
    throw new ApiError("Backend connection is unavailable.", {
      status: 0,
      code: "network_unavailable",
      cause: error,
    })
  } finally {
    limit.done()
  }
}

const retryable = (error) => (
  error?.code === "network_unavailable"
  || error?.code === "timeout"
  || TRANSIENT_STATUSES.includes(error?.status)
)

// A read is safe to repeat: a dropped connection or a gateway hiccup is retried twice
// before the caller sees it.
export const apiGet = async (path, { retries = 2, retryDelayMs = 400, ...options } = {}) => {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await apiFetch(path, options)
    } catch (error) {
      if (attempt >= retries || !retryable(error) || options.signal?.aborted) throw error
    }
    await waitForRetry(retryDelayMs * (attempt + 1) * (attempt + 1), options.signal)
  }
}

export const apiJson = (path, { method = "POST", body, ...options } = {}) =>
  apiFetch(path, {
    ...options,
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  })

export const apiFormData = (path, formData, { method = "POST", ...options } = {}) =>
  apiFetch(path, {
    ...options,
    method,
    body: formData,
  })

const waitForRetry = (delayMs, signal) => new Promise((resolve, reject) => {
  if (signal?.aborted) {
    reject(new DOMException("The operation was aborted.", "AbortError"))
    return
  }
  const timer = setTimeout(resolve, delayMs)
  signal?.addEventListener("abort", () => {
    clearTimeout(timer)
    reject(new DOMException("The operation was aborted.", "AbortError"))
  }, { once: true })
})

export const apiBlob = async (
  path,
  { retries = 0, retryDelayMs = 300, ...options } = {},
) => {
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const response = await fetch(buildApiUrl(path), {
        ...options,
        credentials: "include",
      })
      if (response.ok) return response.blob()
      if (![502, 503, 504].includes(response.status) || attempt === retries) {
        return parseApiResponse(response)
      }
    } catch (error) {
      if (error?.name === "AbortError") throw error
      if (attempt === retries) {
        throw new ApiError("Backend connection is unavailable.", {
          status: 0,
          code: "network_unavailable",
          cause: error,
        })
      }
    }
    await waitForRetry(retryDelayMs * (attempt + 1), options.signal)
  }
  throw new ApiError("Backend connection is unavailable.", {
    status: 0,
    code: "network_unavailable",
  })
}

// This app's first SSE consumer (Work Lot source-image variant processing) -
// lives here alongside every other network primitive rather than its own file,
// so it inherits the same credentials/ApiError handling as apiFetch instead of
// a hand-rolled fetch loop silently skipping that. Yields parsed `data: {...}`
// frames as plain objects; a non-OK initial response is normalized through the
// same parseApiResponse/ApiError path apiFetch already uses (so e.g. a 409
// "already running" response looks like any other API error in this app).
export async function* apiEventStream(path, { body, signal } = {}) {
  let response
  try {
    response = await fetch(buildApiUrl(path), {
      method: "POST",
      credentials: "include",
      signal,
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body ?? {}),
    })
  } catch (error) {
    if (error?.name === "AbortError") throw error
    throw new ApiError("Backend connection is unavailable.", {
      status: 0,
      code: "network_unavailable",
      cause: error,
    })
  }
  if (!response.ok) {
    await parseApiResponse(response)
    return
  }
  if (response.status === 202) {
    // Too big to stream: the server queued it as a background operation.
    const payload = await parseApiResponse(response)
    if (payload?.operation) yield { type: "operation", operation: payload.operation }
    return
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ""
  while (true) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split("\n")
    buffer = lines.pop()
    for (const line of lines) {
      if (!line.startsWith("data: ")) continue
      try {
        yield JSON.parse(line.slice(6))
      } catch {
        // Ignore a malformed frame rather than aborting the whole stream.
      }
    }
  }
}

// Reads the body chunk by chunk so the caller can show how much has arrived;
// `total` is null when the server sends no Content-Length (streamed ZIPs).
async function readBlobWithProgress(response, onProgress) {
  const total = Number(response.headers.get("content-length")) || null
  const reader = response.body.getReader()
  const chunks = []
  let received = 0
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    chunks.push(value)
    received += value.length
    onProgress(received, total)
  }
  return new Blob(chunks, { type: response.headers.get("content-type") || "" })
}

// The name to save a download under: `filename*` holds the exact one (a SKU's em dash),
// `filename` its plain ASCII stand-in.
const dispositionFileName = (disposition) => {
  const exact = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (exact) {
    try {
      return decodeURIComponent(exact[1].trim())
    } catch {
      // A malformed exact name: the plain one below is still good.
    }
  }
  return disposition.match(/filename="?([^";]+)"?/i)?.[1]
}

export const apiDownload = async (path, fallbackName = "download", { onProgress } = {}) => {
  let response
  try {
    response = await fetch(buildApiUrl(path), { credentials: "include" })
  } catch (error) {
    throw new ApiError("Backend connection is unavailable.", {
      status: 0,
      code: "network_unavailable",
      cause: error,
    })
  }
  if (!response.ok) return parseApiResponse(response)
  // A big Work Lot ZIP is prepared in the background: the caller follows the operation.
  if (response.status === 202) return parseApiResponse(response)
  const savedName = dispositionFileName(response.headers.get("content-disposition") || "")
  const blob = onProgress && response.body?.getReader
    ? await readBlobWithProgress(response, onProgress)
    : await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = savedName || fallbackName
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}
