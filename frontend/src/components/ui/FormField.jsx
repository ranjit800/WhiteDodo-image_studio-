import { Children, cloneElement, isValidElement, useId } from "react"
import { useAdminTheme } from "../layout/AdminThemeContext"
import Input from "./Input"
import Select from "./Select"

const FIELD_TYPES = new Set(["input", "select", "textarea", Input, Select])

// Ties the label (and hint/error text) to the field, so clicking the label focuses it and
// screen readers announce it. An explicit `htmlFor` or a child's own `id` always wins.
function withFieldIds(children, fieldId, describedBy) {
  const only = Children.count(children) === 1 ? Children.toArray(children)[0] : null
  if (!isValidElement(only) || !FIELD_TYPES.has(only.type)) {
    return { content: children, labelTarget: null }
  }
  const id = only.props.id || fieldId
  const extra = { id }
  if (describedBy && !only.props["aria-describedby"]) extra["aria-describedby"] = describedBy
  return { content: cloneElement(only, extra), labelTarget: id }
}

export default function FormField({ label, htmlFor, hint, error, className = "", children }) {
  const adminTheme = useAdminTheme()
  const generatedId = useId()
  const labelClasses = adminTheme
    ? "mb-1 block text-xs font-medium text-admin-ink-muted"
    : "mb-1 block text-xs font-medium text-ink-600"
  const hintClasses = adminTheme
    ? "mt-1 text-xs text-admin-ink-faint"
    : "mt-1 text-xs text-ink-400"
  const errorClasses = adminTheme ? "mt-1 text-xs text-admin-danger" : "mt-1 text-xs text-coral-dark"

  const messageId = error || hint ? `${generatedId}-message` : undefined
  const { content, labelTarget } = htmlFor
    ? { content: children, labelTarget: htmlFor }
    : withFieldIds(children, `${generatedId}-field`, messageId)

  return (
    <div className={className}>
      {label ? (
        <label className={labelClasses} htmlFor={labelTarget || undefined}>
          {label}
        </label>
      ) : null}
      {content}
      {error ? (
        <p id={messageId} role="alert" className={errorClasses}>{error}</p>
      ) : hint ? (
        <p id={messageId} className={hintClasses}>{hint}</p>
      ) : null}
    </div>
  )
}
