import { AlertTriangle, RefreshCw } from "lucide-react"
import Button from "./Button"
import EmptyState from "./EmptyState"

// What a page shows when its data could not be loaded: an honest, persistent message
// with a way to try again (never a blank page or a misleading "nothing here yet").
export default function LoadErrorState({
  title = "This couldn't be loaded",
  message,
  onRetry,
}) {
  return (
    <div role="alert">
      <EmptyState
        icon={AlertTriangle}
        title={title}
        description={message || "Check your connection and try again."}
        action={
          <Button variant="secondary" onClick={onRetry || (() => window.location.reload())}>
            <RefreshCw className="h-4 w-4" /> Try again
          </Button>
        }
      />
    </div>
  )
}
