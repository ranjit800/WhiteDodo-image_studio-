import { Loader2 } from "lucide-react"

// Shown inside the layout while a page's code is still downloading (pages load on demand).
export default function PageLoading() {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-admin-ink-muted">
      <Loader2 className="h-4 w-4 animate-spin" /> Loading…
    </p>
  )
}
