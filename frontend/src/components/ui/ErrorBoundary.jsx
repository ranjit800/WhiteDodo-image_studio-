import { Component } from "react"
import { AlertTriangle, RefreshCw } from "lucide-react"
import { useLocation } from "react-router-dom"
import { isChunkLoadError } from "../../lib/chunkLoadError"
import Button from "./Button"

const RELOAD_KEY = "sku-platform:chunk-reload"
const RELOAD_COOLDOWN_MS = 60_000

// After a deploy, a tab opened earlier asks for page files that no longer exist. One
// reload fetches the new ones; the cooldown stops a reload loop if that fails too.
const reloadOnceForNewVersion = () => {
  try {
    const last = JSON.parse(window.sessionStorage.getItem(RELOAD_KEY) || "null")
    if (last?.path === window.location.pathname && Date.now() - last.at < RELOAD_COOLDOWN_MS) {
      return false
    }
    window.sessionStorage.setItem(
      RELOAD_KEY,
      JSON.stringify({ path: window.location.pathname, at: Date.now() }),
    )
  } catch {
    // Storage blocked: still reload once; the fallback shows if it happens again.
  }
  window.location.reload()
  return true
}

class Boundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null, reloading: false }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  componentDidCatch(error, info) {
    console.error("A page failed to render.", error, info?.componentStack)
    if (isChunkLoadError(error) && reloadOnceForNewVersion()) {
      this.setState({ reloading: true })
    }
  }

  componentDidUpdate(previousProps) {
    // Navigating elsewhere gives the next page a fresh start.
    if (this.state.error && previousProps.resetKey !== this.props.resetKey) {
      this.setState({ error: null, reloading: false })
    }
  }

  render() {
    const { error, reloading } = this.state
    if (!error) return this.props.children
    const newVersion = isChunkLoadError(error)
    return (
      <div
        role="alert"
        className={`mx-auto flex max-w-lg flex-col items-center gap-3 rounded-2xl border border-border-warm bg-surface px-6 py-10 text-center ${
          this.props.fullScreen ? "mt-24" : "mt-6"
        }`}
      >
        <span className="flex h-11 w-11 items-center justify-center rounded-full bg-coral/10 text-coral">
          <AlertTriangle className="h-5 w-5" />
        </span>
        <h2 className="text-base font-semibold text-ink">
          {newVersion ? "A new version of the app is available" : "This page ran into a problem"}
        </h2>
        <p className="text-sm text-ink-600">
          {reloading
            ? "Reloading to get the latest version..."
            : newVersion
              ? "Reload the page to continue with the latest version. Your saved work is not affected."
              : "Nothing you saved was lost. Reload the page, or go back and try again. If it keeps happening, tell your administrator what you were doing."}
        </p>
        {reloading ? null : (
          <div className="mt-2 flex flex-wrap justify-center gap-2">
            <Button onClick={() => window.location.reload()}>
              <RefreshCw className="h-4 w-4" />
              Reload page
            </Button>
            <Button variant="secondary" onClick={() => window.history.back()}>
              Go back
            </Button>
          </div>
        )}
      </div>
    )
  }
}

// Keeps a crash in one page from blanking the whole app; it clears on navigation.
export default function ErrorBoundary({ children, fullScreen = false }) {
  const location = useLocation()
  return (
    <Boundary resetKey={location.pathname} fullScreen={fullScreen}>
      {children}
    </Boundary>
  )
}
