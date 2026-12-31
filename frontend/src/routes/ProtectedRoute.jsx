import { Navigate, useLocation } from "react-router-dom"
import useAuthStore from "../store/useAuthStore"

export default function ProtectedRoute({ children }) {
  const user = useAuthStore((state) => state.user)
  const status = useAuthStore((state) => state.status)
  const location = useLocation()

  if (status === "idle" || status === "loading") return null
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />

  return children
}
