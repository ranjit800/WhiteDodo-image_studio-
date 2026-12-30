import { useAdminTheme } from "../layout/AdminThemeContext"

export default function PageHeader({ title, description, actions }) {
  const adminTheme = useAdminTheme()
  const titleClasses = adminTheme
    ? "font-sans text-xl font-semibold text-admin-ink"
    : "font-display text-xl font-semibold text-ink"
  const descriptionClasses = adminTheme
    ? "mt-1 text-sm text-admin-ink-muted"
    : "mt-1 text-sm text-ink-600"

  return (
    <div className="mb-6 flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-start">
      <div>
        <h1 className={titleClasses}>{title}</h1>
        {description ? <p className={descriptionClasses}>{description}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  )
}
