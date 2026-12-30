import { ChevronDown } from "lucide-react"
import { useAdminTheme } from "../layout/AdminThemeContext"
import { useCollapsibleSection } from "./collapsibleSections"

// A step's section: its title, description, actions and body. Steps aren't numbered.
export default function NumberedSection({ id, title, description, actions, children }) {
  const adminTheme = useAdminTheme()
  // Only on a page that collapses its sections; everywhere else nothing changes.
  const collapsible = useCollapsibleSection(id)
  const collapsed = Boolean(collapsible?.collapsed)
  const titleClasses = adminTheme
    ? "font-sans text-lg font-semibold text-admin-ink"
    : "font-display text-lg font-semibold text-ink"
  const descriptionClasses = adminTheme
    ? "mt-0.5 text-sm text-admin-ink-muted"
    : "mt-0.5 text-sm text-ink-600"
  const toggleClasses = adminTheme
    ? "mt-0.5 flex h-8 w-6 shrink-0 items-center justify-center rounded-full text-admin-ink-muted hover:bg-admin-surface-sunken hover:text-admin-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-admin-accent"
    : "mt-0.5 flex h-8 w-6 shrink-0 items-center justify-center rounded-full text-ink-600 hover:bg-cream-100 hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-coral"

  return (
    <section id={id} className="mb-8 scroll-mt-32">
      <div className={`${collapsed ? "" : "mb-4 "}flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-start`}>
        {/* The title keeps a readable width; a long row of actions wraps instead of
            squeezing the title or overflowing the page. */}
        <div className="flex min-w-0 items-start gap-3 sm:min-w-[18rem]">
          {collapsible ? (
            <button
              type="button"
              className={toggleClasses}
              aria-expanded={!collapsed}
              aria-controls={`${id}-body`}
              aria-label={`${collapsed ? "Expand" : "Collapse"} ${title}`}
              title={collapsed ? "Expand this section" : "Collapse this section"}
              onClick={collapsible.toggle}
            >
              <ChevronDown className={`h-4 w-4 transition-transform ${collapsed ? "-rotate-90" : ""}`} />
            </button>
          ) : null}
          <div>
            <h2
              className={collapsible ? `${titleClasses} cursor-pointer select-none` : titleClasses}
              onClick={collapsible?.toggle}
            >
              {title}
            </h2>
            {description ? <p className={descriptionClasses}>{description}</p> : null}
          </div>
        </div>
        {/* A collapsed section keeps its actions and body mounted (hidden), so unsaved
            edits, uploads and open dialogs survive folding it away. */}
        {actions ? <div className="flex min-w-0 flex-wrap items-center gap-2 sm:justify-end" hidden={collapsed || undefined}>{actions}</div> : null}
      </div>
      {collapsible ? <div id={`${id}-body`} hidden={collapsed}>{children}</div> : children}
    </section>
  )
}
