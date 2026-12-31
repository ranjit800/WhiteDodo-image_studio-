import { useEffect, useState } from "react"
import { BrowserRouter } from "react-router-dom"
import { ToastContainer } from "react-toastify"
import AppRoutes from "./routes/AppRoutes"
import ErrorBoundary from "./components/ui/ErrorBoundary"
import MaintenanceScreen from "./components/ui/MaintenanceScreen"
import { AUTH_UNAUTHORIZED_EVENT, SERVICE_LOCKED_EVENT } from "./lib/apiClient"
import { getSystemStatus } from "./features/admin/api/systemApi"
import useAuthStore from "./store/useAuthStore"

const toastContainer = (
  <ToastContainer
    position="top-right"
    className="app-toasts"
    autoClose={4500}
    closeOnClick
    newestOnTop
    limit={4}
    pauseOnFocusLoss
    pauseOnHover
    role="status"
    theme="light"
    toastClassName="app-toast"
  />
)

const App = () => {
  const bootstrap = useAuthStore((state) => state.bootstrap)
  const [locked, setLocked] = useState(false)

  useEffect(() => {
    bootstrap()
  }, [bootstrap])

  useEffect(() => {
    const expireSession = () => useAuthStore.setState({ user: null, status: "ready" })
    const onLocked = () => setLocked(true)
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, expireSession)
    window.addEventListener(SERVICE_LOCKED_EVENT, onLocked)
    return () => {
      window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, expireSession)
      window.removeEventListener(SERVICE_LOCKED_EVENT, onLocked)
    }
  }, [])

  useEffect(() => {
    // Detect an already-active lockdown on load (the status probe stays reachable).
    getSystemStatus()
      .then((status) => setLocked(Boolean(status?.locked)))
      .catch(() => {})
  }, [])

  if (locked) {
    return (
      <>
        <MaintenanceScreen onUnlocked={() => setLocked(false)} />
        {toastContainer}
      </>
    )
  }

  return (
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <ErrorBoundary fullScreen>
        <AppRoutes />
      </ErrorBoundary>
      {toastContainer}
    </BrowserRouter>
  )
}

export default App
