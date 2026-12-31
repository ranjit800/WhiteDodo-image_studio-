import { Navigate } from "react-router-dom"
import ProtectedRoute from "./ProtectedRoute"
import useAuthStore from "../store/useAuthStore"

export default function RoleRoute({ roles, children }) {
  const user = useAuthStore((state) => state.user)

  return (
    <ProtectedRoute>
      {user && !roles.includes(user.role) ? <Navigate to="/" replace /> : children}
    </ProtectedRoute>
  )
}
