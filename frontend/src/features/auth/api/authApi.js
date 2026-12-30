import { apiGet, apiJson } from "../../../lib/apiClient"

export const login = (email, password) => apiJson("/api/auth/login", { body: { email, password } })

// Asks for an account: nobody can sign in until the Super Admin accepts it.
export const requestAccess = ({ name, email, password }) =>
  apiJson("/api/auth/signup", { body: { name, email, password } })

export const logout = () => apiJson("/api/auth/logout")

export const fetchCurrentUser = () => apiGet("/api/auth/me")

// A one-time tutorial the user finished or skipped, remembered on the account.
export const markTutorialSeen = (tutorial) => apiJson(`/api/auth/me/tutorials/${tutorial}/seen`)
