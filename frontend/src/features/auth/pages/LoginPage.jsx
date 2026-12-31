import { useState } from "react"
import { Navigate, useLocation, useNavigate } from "react-router-dom"
import { toast } from "react-toastify"
import useAuthStore, { ROLE_HOME } from "../../../store/useAuthStore"
// A WebP copy of "flowing-fashion catalog mosaic.png" (about 120 KB instead of 2.1 MB).
import loginBackground from "../../../assets/Images/login-background.webp"
import logoDark from "../../../assets/dodo_logo_New-use-darkmode.png"
import RequestAccessForm from "../components/RequestAccessForm"
import { GLASS_BUTTON, GLASS_INPUT, GLASS_LABEL, GLASS_LINK } from "../loginStyles"

export default function LoginPage() {
  const user = useAuthStore((state) => state.user)
  const login = useAuthStore((state) => state.login)
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [submitting, setSubmitting] = useState(false)
  const [requesting, setRequesting] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()

  if (user) {
    const from = location.state?.from?.pathname || ROLE_HOME[user.role] || "/"
    return <Navigate to={from} replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    try {
      const loggedInUser = await login(email, password)
      navigate(ROLE_HOME[loggedInUser.role] || "/", { replace: true })
    } catch (error) {
      toast.error(error.message || "Login failed.")
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="relative isolate flex min-h-screen items-center justify-center overflow-hidden bg-[#0a0c1c] px-4">
      {/* The photo walls run along both sides; the card sits in the dark middle. */}
      <div
        aria-hidden="true"
        data-testid="login-background"
        className="absolute inset-0 -z-10 bg-cover bg-center"
        style={{ backgroundImage: `url(${loginBackground})` }}
      />
      <div
        aria-hidden="true"
        className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_center,rgba(10,12,28,0.1)_0%,rgba(10,12,28,0.35)_60%,rgba(10,12,28,0.7)_100%)]"
      />
      <div className="relative w-full max-w-sm">
        {/* A violet glow behind the glass, like the light strips in the photo. */}
        <div
          aria-hidden="true"
          className="absolute -inset-10 -z-10 rounded-full bg-linear-to-br from-violet-600/30 via-indigo-500/15 to-transparent blur-3xl"
        />
        <div
          data-testid="login-card"
          className="login-glass rounded-3xl border border-white/15 bg-[#12132e]/40 bg-linear-to-b from-white/12 to-white/4 p-7 shadow-[inset_0_1px_0_rgba(255,255,255,0.18),0_30px_80px_-20px_rgba(5,6,20,0.85)] backdrop-blur-2xl backdrop-saturate-150 scheme-dark"
        >
          <div className="mb-6 flex items-center gap-2">
            <img src={logoDark} alt="Dodo" className="h-9 w-9 shrink-0 object-contain" />
            <h1 className="font-display text-lg font-semibold text-white">E Commerce Image Studio</h1>
          </div>
          {requesting ? (
            <RequestAccessForm onBack={() => setRequesting(false)} />
          ) : (
            <>
              <p className="mb-6 text-sm text-white/65">Sign in to continue.</p>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label htmlFor="login-email" className={GLASS_LABEL}>Email</label>
                  <input
                    id="login-email"
                    name="email"
                    type="email"
                    autoComplete="username"
                    autoFocus
                    required
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    className={GLASS_INPUT}
                  />
                </div>
                <div>
                  <label htmlFor="login-password" className={GLASS_LABEL}>Password</label>
                  <input
                    id="login-password"
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    className={GLASS_INPUT}
                  />
                </div>
                <button type="submit" disabled={submitting} className={GLASS_BUTTON}>
                  {submitting ? "Signing in..." : "Sign in"}
                </button>
              </form>
              <p className="mt-5 text-center text-sm text-white/65">
                Don&apos;t have an account?{" "}
                <button type="button" onClick={() => setRequesting(true)} className={GLASS_LINK}>Request access</button>
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
