import { useAdminTheme } from "../layout/AdminThemeContext"

export default function EmptyState({ icon: Icon, title, description, action }) {
  const adminTheme = useAdminTheme()
  const wrapperClasses = adminTheme
    ? "rounded-2xl border border-dashed border-admin-border bg-admin-surface-sunken/60"
    : "rounded-2xl border border-dashed border-border-warm bg-cream-100/60"
  const iconClasses = adminTheme ? "h-8 w-8 text-admin-ink-faint" : "h-8 w-8 text-ink-400"
  const titleClasses = adminTheme
    ? "text-sm font-medium text-admin-ink-muted"
    : "text-sm font-medium text-ink-600"
  const descriptionClasses = adminTheme
    ? "max-w-sm text-sm text-admin-ink-faint"
    : "max-w-sm text-sm text-ink-400"

  return (
    <div className={`flex flex-col items-center justify-center gap-2 px-6 py-14 text-center ${wrapperClasses}`}>
      {Icon ? <Icon className={iconClasses} /> : null}
      <p className={titleClasses}>{title}</p>
      {description ? <p className={descriptionClasses}>{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  )
}
