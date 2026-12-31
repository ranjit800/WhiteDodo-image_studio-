import { act } from "react"
import { createRoot } from "react-dom/client"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { toast } from "react-toastify"
import LoginPage from "./LoginPage"
import { requestAccess } from "../api/authApi"
import useAuthStore from "../../../store/useAuthStore"

vi.mock("react-router-dom", () => ({
  Navigate: () => null,
  useLocation: () => ({ pathname: "/login" }),
  useNavigate: () => vi.fn(),
}))
vi.mock("react-toastify", () => ({ toast: { error: vi.fn() } }))
vi.mock("../api/authApi", async (importOriginal) => ({
  ...(await importOriginal()),
  requestAccess: vi.fn(),
}))

describe("LoginPage", () => {
  let container
  let root
  let initialState

  beforeEach(() => {
    globalThis.IS_REACT_ACT_ENVIRONMENT = true
    initialState = useAuthStore.getState()
    useAuthStore.setState({ user: null })
    container = document.createElement("div")
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(() => {
    act(() => root.unmount())
    container.remove()
    useAuthStore.setState(initialState, true)
  })

  it("shows the fashion mosaic behind the sign-in card", () => {
    act(() => root.render(<LoginPage />))

    const background = container.querySelector("[data-testid='login-background']")
    expect(background).not.toBeNull()
    expect(background.getAttribute("aria-hidden")).toBe("true")
    expect(background.style.backgroundImage).toContain("login-background")

    expect(container.querySelector("#login-email")).not.toBeNull()
    expect(container.querySelector("#login-password")).not.toBeNull()
    expect(container.querySelector("button[type='submit']").textContent).toBe("Sign in")
  })

  it("puts the sign-in form on the glass card", () => {
    act(() => root.render(<LoginPage />))

    const card = container.querySelector("[data-testid='login-card']")
    expect(card).not.toBeNull()
    expect(card.textContent).toContain("E Commerce Image Studio")
    expect(card.querySelector("img[alt='Dodo']").getAttribute("src")).toContain("dodo_logo_New-use-darkmode")
    expect(card.querySelector("form #login-email")).not.toBeNull()
    expect(card.querySelector("form button[type='submit']")).not.toBeNull()
  })

  describe("requesting access", () => {
    const button = (label) => [...container.querySelectorAll("button")]
      .find((item) => item.textContent.trim() === label)
    const setValue = (selector, value) => {
      const input = container.querySelector(selector)
      Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set.call(input, value)
      input.dispatchEvent(new Event("input", { bubbles: true }))
    }
    const fill = ({ password = "correct-horse", confirm = password } = {}) => act(() => {
      setValue("#signup-name", "Asha Rao")
      setValue("#signup-email", "asha@example.com")
      setValue("#signup-password", password)
      setValue("#signup-confirm", confirm)
    })
    const openForm = () => {
      act(() => root.render(<LoginPage />))
      act(() => button("Request access").click())
    }
    const submit = () => act(async () => {
      container.querySelector("form").dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }))
    })

    afterEach(() => vi.clearAllMocks())

    it("offers it under the sign-in form, and can go back", () => {
      act(() => root.render(<LoginPage />))
      expect(container.textContent).toContain("Don't have an account?")
      expect(container.querySelector("#signup-name")).toBeNull()

      act(() => button("Request access").click())
      expect(container.querySelector("#login-email")).toBeNull()
      expect(container.querySelector("#signup-name")).not.toBeNull()
      expect(container.querySelector("#signup-email")).not.toBeNull()
      expect(container.querySelector("#signup-password").type).toBe("password")
      expect(container.querySelector("#signup-confirm").type).toBe("password")

      act(() => button("Back to sign in").click())
      expect(container.querySelector("#login-email")).not.toBeNull()
    })

    it("never asks for a role", () => {
      openForm()

      expect(container.querySelector("select")).toBeNull()
      expect(container.textContent).not.toMatch(/role/i)
    })

    it("sends the request and says what happens next", async () => {
      requestAccess.mockResolvedValue({ message: "Your request was sent." })
      openForm()
      fill()

      await submit()

      expect(requestAccess).toHaveBeenCalledWith({
        name: "Asha Rao",
        email: "asha@example.com",
        password: "correct-horse",
      })
      expect(container.textContent).toContain("You can sign in once an admin approves it.")
      expect(container.querySelector("#signup-name")).toBeNull()

      act(() => button("Back to sign in").click())
      expect(container.querySelector("#login-email")).not.toBeNull()
    })

    it("sends nothing when the passwords differ", async () => {
      openForm()
      fill({ confirm: "something-else" })

      await submit()

      expect(requestAccess).not.toHaveBeenCalled()
      expect(container.textContent).toContain("The passwords don't match.")
    })

    it("sends nothing when the password is too short", async () => {
      openForm()
      fill({ password: "short" })

      await submit()

      expect(requestAccess).not.toHaveBeenCalled()
      expect(container.textContent).toContain("at least 8 characters")
    })

    it("shows why a request failed, and keeps what was typed", async () => {
      requestAccess.mockRejectedValue(new Error("Too many requests right now. Please try again later."))
      openForm()
      fill()

      await submit()

      expect(toast.error).toHaveBeenCalledWith("Too many requests right now. Please try again later.")
      expect(container.querySelector("#signup-email").value).toBe("asha@example.com")
    })
  })
})
