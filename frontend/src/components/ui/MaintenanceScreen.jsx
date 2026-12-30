import { useState } from "react"
import useAuthStore from "../../store/useAuthStore"
import { unlockSystem } from "../../features/admin/api/systemApi"

// Shown app-wide when the backend reports an emergency lockdown. A Super Admin can
// sign in here (the recovery path the backend still allows while locked) and unlock.
export default function MaintenanceScreen({ onUnlocked }) {
  const user = useAuthStore((state) => state.user)
  const login = useAuthStore((state) => state.login)
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")

  const isSuperAdmin = user?.role === "super_admin"

  const handleLogin = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError("")
    try {
      const signedIn = await login(email, password)
      if (signedIn?.role !== "super_admin") {
        setError("Only an administrator can restore service.")
      }
    } catch (err) {
      setError(err?.message || "Sign in failed.")
    } finally {
      setBusy(false)
    }
  }

  const handleUnlock = async () => {
    setBusy(true)
    setError("")
    try {
      await unlockSystem()
      onUnlocked?.()
    } catch (err) {
      setError(err?.message || "Failed to unlock. Try again.")
    } finally {
      setBusy(false)
    }
  }

  const buttonClasses =
    "w-full rounded-full bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
  const inputClasses =
    "w-full rounded-lg border border-slate-700 bg-slate-800 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"

  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-slate-950 px-4 text-slate-100">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 shadow-2xl">
        <div className="mb-4 flex items-center gap-3">
          <span aria-hidden className="text-2xl">🔒</span>
          <h1 className="text-xl font-semibold">Service locked</h1>
        </div>
        <p className="mb-6 text-sm text-slate-400">
          The platform has been locked by an administrator and is temporarily unavailable.
        </p>

        {isSuperAdmin ? (
          <button type="button" onClick={handleUnlock} disabled={busy} className={buttonClasses}>
            {busy ? "Unlocking..." : "Unlock service"}
          </button>
        ) : (
          <form onSubmit={handleLogin} className="space-y-3">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Administrator recovery
            </p>
            <input
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="Email"
              className={inputClasses}
            />
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Password"
              className={inputClasses}
            />
            <button type="submit" disabled={busy} className={buttonClasses}>
              {busy ? "Signing in..." : "Sign in to restore"}
            </button>
          </form>
        )}

        {error ? <p className="mt-4 text-sm text-rose-400">{error}</p> : null}
      </div>
    </div>
  )
}
