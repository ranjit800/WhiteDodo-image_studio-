import { useState } from "react"
import { toast } from "react-toastify"
import { requestAccess } from "../api/authApi"
import { GLASS_BUTTON, GLASS_INPUT, GLASS_LABEL, GLASS_LINK } from "../loginStyles"

const MIN_PASSWORD_LENGTH = 8

// Asking for an account. It holds no role: the Super Admin chooses that on accepting, and
// the person can sign in only from then on.
export default function RequestAccessForm({ onBack }) {
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" })
  const [problem, setProblem] = useState("")
  const [submitting, setSubmitting] = useState(false)
  const [sent, setSent] = useState(false)

  const bind = (field) => ({
    value: form[field],
    onChange: (event) => setForm({ ...form, [field]: event.target.value }),
  })

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (form.password.length < MIN_PASSWORD_LENGTH) {
      setProblem(`Use at least ${MIN_PASSWORD_LENGTH} characters for the password.`)
      return
    }
    if (form.password !== form.confirm) {
      setProblem("The passwords don't match.")
      return
    }
    setProblem("")
    setSubmitting(true)
    try {
      await requestAccess({ name: form.name, email: form.email, password: form.password })
      setSent(true)
    } catch (error) {
      toast.error(error.message || "Couldn't send your request.")
    } finally {
      setSubmitting(false)
    }
  }

  if (sent) {
    return (
      <div className="space-y-5" role="status">
        <div>
          <p className="text-sm font-semibold text-white">Request sent</p>
          <p className="mt-1 text-sm text-white/75">You can sign in once an admin approves it.</p>
        </div>
        <button type="button" onClick={onBack} className={GLASS_BUTTON}>Back to sign in</button>
      </div>
    )
  }

  return (
    <>
      <p className="mb-6 text-sm text-white/65">Ask for an account. An admin will review your request.</p>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="signup-name" className={GLASS_LABEL}>Name</label>
          <input id="signup-name" name="name" autoComplete="name" autoFocus required maxLength={120} {...bind("name")} className={GLASS_INPUT} />
        </div>
        <div>
          <label htmlFor="signup-email" className={GLASS_LABEL}>Email</label>
          <input id="signup-email" name="email" type="email" autoComplete="email" required {...bind("email")} className={GLASS_INPUT} />
        </div>
        <div>
          <label htmlFor="signup-password" className={GLASS_LABEL}>Password</label>
          <input id="signup-password" name="password" type="password" autoComplete="new-password" required maxLength={256} {...bind("password")} className={GLASS_INPUT} />
        </div>
        <div>
          <label htmlFor="signup-confirm" className={GLASS_LABEL}>Confirm password</label>
          <input id="signup-confirm" name="confirm" type="password" autoComplete="new-password" required maxLength={256} {...bind("confirm")} className={GLASS_INPUT} />
        </div>
        {problem ? <p role="alert" className="text-sm text-rose-200">{problem}</p> : null}
        <button type="submit" disabled={submitting} className={GLASS_BUTTON}>
          {submitting ? "Sending..." : "Send request"}
        </button>
      </form>
      <p className="mt-5 text-center text-sm">
        <button type="button" onClick={onBack} className={GLASS_LINK}>Back to sign in</button>
      </p>
    </>
  )
}
