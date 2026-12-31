import { Navigate } from "react-router-dom"
import useAuthStore, { ROLE_HOME } from "../store/useAuthStore"

export default function HomeGate() {
  const user = useAuthStore((state) => state.user)
  const status = useAuthStore((state) => state.status)

  if (status === "idle" || status === "loading") return null
  if (!user) return <Navigate to="/login" replace />

  return <Navigate to={ROLE_HOME[user.role] || "/login"} replace />
}
