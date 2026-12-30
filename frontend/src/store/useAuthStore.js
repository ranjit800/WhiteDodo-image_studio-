import { create } from "zustand"
import {
  fetchCurrentUser,
  login as loginRequest,
  logout as logoutRequest,
  markTutorialSeen as markTutorialSeenRequest,
} from "../features/auth/api/authApi"
import { ApiError } from "../lib/apiClient"

export const ROLE_HOME = {
  super_admin: "/admin/users",
  team_leader: "/projects",
  qc: "/qc",
  employee: "/tasks",
}

const useAuthStore = create((set) => ({
  user: null,
  status: "idle", // "idle" | "loading" | "ready" | "error"

  bootstrap: async () => {
    set({ status: "loading" })
    try {
      const { user } = await fetchCurrentUser()
      set({ user, status: "ready" })
    } catch (error) {
      // A 401 here just means "not logged in yet" - not an app error.
      if (!(error instanceof ApiError) || error.status !== 401) {
        console.error("Failed to load session", error)
      }
      set({ user: null, status: "ready" })
    }
  },

  login: async (email, password) => {
    const { user } = await loginRequest(email, password)
    set({ user, status: "ready" })
    return user
  },

  logout: async () => {
    await logoutRequest().catch(() => {})
    set({ user: null, status: "ready" })
  },

  // Remembered at once, so the tutorial never reopens this session even if saving fails.
  markTutorialSeen: async (tutorial) => {
    set((state) => (state.user ? {
      user: {
        ...state.user,
        seenTutorials: [...new Set([...(state.user.seenTutorials || []), tutorial])],
      },
    } : {}))
    try {
      const { user } = await markTutorialSeenRequest(tutorial)
      if (user) set({ user })
    } catch (error) {
      console.error("Failed to save the tutorial as seen", error)
    }
  },
}))

export default useAuthStore
