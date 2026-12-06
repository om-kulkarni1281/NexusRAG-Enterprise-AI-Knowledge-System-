import { useState, useEffect, useMemo, useRef } from 'react'
import { createPortal } from 'react-dom'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { changePassword } from '../services/auth'
import { clearDocumentCache } from '../services/documents'

const IconClose = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
  </svg>
)

const IconLock = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
  </svg>
)

const IconEye = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
  </svg>
)

const IconEyeOff = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21" />
  </svg>
)

const IconShieldCheck = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
  </svg>
)

const IconAlertCircle = ({ className = 'w-4 h-4' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
  </svg>
)

const IconCheck = ({ className = 'w-3.5 h-3.5' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.2} d="M5 13l4 4L19 7" />
  </svg>
)

const IconSpinner = ({ className = 'w-3.5 h-3.5 animate-spin' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" aria-hidden="true">
    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
  </svg>
)

const IconKeyRound = ({ className = 'w-5 h-5' }) => (
  <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.8} d="M15 7a2 2 0 012 2m4 0a6 6 0 01-7.743 5.743L11 17H9v2H7v2H4a1 1 0 01-1-1v-2.586a1 1 0 01.293-.707l5.964-5.964A6 6 0 1121 9z" />
  </svg>
)

const COMMON_WEAK_PASSWORDS = new Set([
  'password',
  'password123',
  'password123!',
  'password@123',
  'password1234',
  'p@ssword1234',
  'p@ssw0rd1234',
  '123456789012',
  '1234567890123',
  'qwerty123456',
  'qwerty@12345',
  'qwertyuiop12',
  'letmein12345',
  'welcome12345',
  'welcome@1234',
  'changeme1234',
  'changeme@123',
  'admin1234567',
  'admin@123456',
  'nexusrag1234',
  'enterpriserag',
  'hr-demo-2026',
  'eng-demo-2026',
  'fin-demo-2026',
  'admin-demo-2026',
])

const WEAK_BASE_STEMS = [
  'password',
  'qwerty',
  'letmein',
  'welcome',
  'changeme',
  '12345678',
  'abcdefgh',
  'iloveyou',
  'admin123',
  'trustno1',
]

function normalizeLeet(val) {
  return val
    .replace(/@/g, 'a')
    .replace(/0/g, 'o')
    .replace(/1/g, 'i')
    .replace(/3/g, 'e')
    .replace(/\$/g, 's')
    .replace(/!/g, 'i')
}

export function evaluatePasswordPolicy(newPwd, currentPwd = '', userEmail = '') {
  const lowered = newPwd.trim().toLowerCase()
  const normalizedAlnum = normalizeLeet(lowered).replace(/[^a-z0-9]/g, '')
  const emailLocal =
    userEmail && userEmail.includes('@') ? userEmail.split('@')[0].trim().toLowerCase() : ''

  const hasMinLength = newPwd.length >= 12
  const withinMaxLength = newPwd.length <= 128
  const hasUpper = /[A-Z]/.test(newPwd)
  const hasLower = /[a-z]/.test(newPwd)
  const hasDigit = /\d/.test(newPwd)
  const hasSpecial = /[^A-Za-z0-9\s]/.test(newPwd)
  const noRepeats = !/(.)\1{3,}/i.test(newPwd)
  const notCommon =
    !COMMON_WEAK_PASSWORDS.has(lowered) &&
    !WEAK_BASE_STEMS.some((stem) => normalizedAlnum.includes(stem))
  const noEmailLocal = !(emailLocal.length >= 4 && lowered.includes(emailLocal))
  const differsFromCurrent = Boolean(newPwd) && (!currentPwd || newPwd !== currentPwd)

  let score = 0
  if (hasMinLength) score += 1
  if (newPwd.length >= 16) score += 1
  if (hasUpper && hasLower) score += 1
  if (hasDigit && hasSpecial) score += 1
  if (notCommon && noRepeats && noEmailLocal) score += 1

  let label = 'Too Short'
  let barColor = 'bg-rose-500'
  let textColor = 'text-rose-500'
  let widthPct = newPwd ? Math.min(20, Math.round((newPwd.length / 12) * 20)) : 0

  if (newPwd.length > 0) {
    if (!hasMinLength || !notCommon || !noRepeats || !noEmailLocal) {
      label = !notCommon ? 'Compromised / Common' : 'Weak'
      barColor = 'bg-rose-500'
      textColor = 'text-rose-500'
      widthPct = 25
    } else if (score <= 2) {
      label = 'Weak'
      barColor = 'bg-rose-500'
      textColor = 'text-rose-500'
      widthPct = 35
    } else if (score === 3) {
      label = 'Fair'
      barColor = 'bg-amber-500'
      textColor = 'text-amber-500'
      widthPct = 60
    } else if (score === 4) {
      label = 'Good'
      barColor = 'bg-cyan-500'
      textColor = 'text-cyan-500'
      widthPct = 82
    } else {
      label = 'Strong'
      barColor = 'bg-emerald-500'
      textColor = 'text-emerald-500'
      widthPct = 100
    }
  }

  const isValid =
    hasMinLength &&
    withinMaxLength &&
    hasUpper &&
    hasLower &&
    hasDigit &&
    hasSpecial &&
    noRepeats &&
    notCommon &&
    noEmailLocal &&
    differsFromCurrent

  return {
    hasMinLength,
    withinMaxLength,
    hasUpper,
    hasLower,
    hasDigit,
    hasSpecial,
    noRepeats,
    notCommon,
    noEmailLocal,
    differsFromCurrent,
    label,
    barColor,
    textColor,
    widthPct,
    isValid,
  }
}

export default function ChangePasswordModal({ isOpen, onClose }) {
  const { user, setUser } = useAuth()
  const navigate = useNavigate()
  const currentInputRef = useRef(null)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  const [showCurrent, setShowCurrent] = useState(false)
  const [showNew, setShowNew] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)

  const [touched, setTouched] = useState({ current: false, new: false, confirm: false })
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  const policy = useMemo(
    () => evaluatePasswordPolicy(newPassword, currentPassword, user?.email || ''),
    [newPassword, currentPassword, user?.email]
  )

  const passwordsMatch = Boolean(confirmPassword) && newPassword === confirmPassword

  useEffect(() => {
    if (!isOpen) return
    setCurrentPassword('')
    setNewPassword('')
    setConfirmPassword('')
    setShowCurrent(false)
    setShowNew(false)
    setShowConfirm(false)
    setTouched({ current: false, new: false, confirm: false })
    setSubmitting(false)
    setError(null)
    const timer = setTimeout(() => currentInputRef.current?.focus(), 40)
    return () => clearTimeout(timer)
  }, [isOpen])

  useEffect(() => {
    if (!isOpen) return
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !submitting) {
        onClose()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, submitting, onClose])

  if (!isOpen) return null

  const getInlineValidationError = () => {
    if (!currentPassword.trim()) {
      return 'Please enter your current password.'
    }
    if (!policy.hasMinLength) {
      return 'New password must be at least 12 characters long.'
    }
    if (!policy.withinMaxLength) {
      return 'New password must not exceed 128 characters.'
    }
    if (!policy.differsFromCurrent) {
      return 'New password must be different from your current password.'
    }
    if (!(policy.hasUpper && policy.hasLower && policy.hasDigit && policy.hasSpecial)) {
      return 'Include uppercase, lowercase, a number, and a special character.'
    }
    if (!policy.noRepeats) {
      return 'Avoid 4 or more repeated identical characters in a row.'
    }
    if (!policy.notCommon) {
      return 'This password is too common or easily guessed. Choose a unique passphrase.'
    }
    if (!policy.noEmailLocal) {
      return 'New password must not contain your account email username.'
    }
    if (!confirmPassword) {
      return 'Please confirm your new password.'
    }
    if (newPassword !== confirmPassword) {
      return 'New password and confirmation password do not match.'
    }
    return null
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setTouched({ current: true, new: true, confirm: true })
    setError(null)

    const validationError = getInlineValidationError()
    if (validationError) {
      setError(validationError)
      return
    }

    setSubmitting(true)
    try {
      const result = await changePassword({
        currentPassword,
        newPassword,
        confirmPassword,
      })

      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      clearDocumentCache()
      sessionStorage.removeItem('nexus_user_session')
      setUser(null)
      onClose()

      navigate('/login', {
        replace: true,
        state: {
          passwordChangedMessage:
            result?.message ||
            'Password changed successfully. Please log in again with your new password.',
        },
      })
    } catch (err) {
      const detail = err?.response?.data?.detail
      const message =
        typeof detail === 'string'
          ? detail
          : Array.isArray(detail) && detail[0]?.msg
          ? detail[0].msg
          : 'Unable to update password. Please verify your entries and try again.'
      setError(message)
    } finally {
      setSubmitting(false)
    }
  }

  const criteriaItems = [
    { ok: policy.hasMinLength, label: 'At least 12 characters' },
    {
      ok: policy.hasUpper && policy.hasLower,
      label: 'Uppercase & lowercase letters',
    },
    {
      ok: policy.hasDigit && policy.hasSpecial,
      label: 'Number & special character',
    },
    {
      ok: Boolean(newPassword) && policy.notCommon && policy.noRepeats && policy.noEmailLocal,
      label: 'Not common, repetitive, or email-based',
    },
    {
      ok: Boolean(newPassword) && policy.differsFromCurrent,
      label: 'Different from current password',
    },
  ]

  return createPortal(
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center p-4 bg-black/55 backdrop-blur-sm animate-fade-in"
      onClick={() => {
        if (!submitting) onClose()
      }}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="change-password-title"
        aria-describedby="change-password-desc"
        className="w-full max-w-md rounded-2xl border border-black/10 dark:border-white/10 bg-white dark:bg-[#0D1420] shadow-2xl shadow-black/25 dark:shadow-black/70 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 px-6 pt-5 pb-4 border-b border-black/5 dark:border-white/10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-500 shrink-0">
              <IconKeyRound className="w-5 h-5" />
            </div>
            <div>
              <h2
                id="change-password-title"
                className="text-base font-bold text-slate-900 dark:text-slate-100 leading-tight"
              >
                Change Password
              </h2>
              <p
                id="change-password-desc"
                className="text-xs text-slate-500 dark:text-slate-400 mt-0.5"
              >
                Updating your password signs out all active sessions.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close Change Password modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-black/5 dark:hover:bg-white/5 transition-colors disabled:opacity-40"
          >
            <IconClose className="w-4 h-4" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} noValidate className="p-6 space-y-4">
          {error && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/25 text-rose-600 dark:text-rose-400 text-xs flex items-start gap-2.5"
            >
              <IconAlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Current Password */}
          <div>
            <label
              htmlFor="cp-current-password"
              className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5"
            >
              Current Password
            </label>
            <div className="relative">
              <IconLock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                ref={currentInputRef}
                id="cp-current-password"
                name="currentPassword"
                type={showCurrent ? 'text' : 'password'}
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                onBlur={() => setTouched((prev) => ({ ...prev, current: true }))}
                disabled={submitting}
                placeholder="Enter your current password"
                className="w-full h-11 pl-10 pr-11 rounded-xl border border-black/10 dark:border-white/10 bg-slate-50 dark:bg-black/25 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500/50 transition-all"
              />
              <button
                type="button"
                onClick={() => setShowCurrent((prev) => !prev)}
                disabled={submitting}
                aria-label={showCurrent ? 'Hide current password' : 'Show current password'}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition-colors"
              >
                {showCurrent ? <IconEyeOff className="w-4 h-4" /> : <IconEye className="w-4 h-4" />}
              </button>
            </div>
            {touched.current && !currentPassword.trim() && (
              <p className="mt-1 text-[11px] text-rose-500">Current password is required.</p>
            )}
          </div>

          {/* New Password */}
          <div>
            <label
              htmlFor="cp-new-password"
              className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5"
            >
              New Password
            </label>
            <div className="relative">
              <IconLock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="cp-new-password"
                name="newPassword"
                type={showNew ? 'text' : 'password'}
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                onBlur={() => setTouched((prev) => ({ ...prev, new: true }))}
                disabled={submitting}
                placeholder="Minimum 12 characters"
                className="w-full h-11 pl-10 pr-11 rounded-xl border border-black/10 dark:border-white/10 bg-slate-50 dark:bg-black/25 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500/50 transition-all"
              />
              <button
                type="button"
                onClick={() => setShowNew((prev) => !prev)}
                disabled={submitting}
                aria-label={showNew ? 'Hide new password' : 'Show new password'}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition-colors"
              >
                {showNew ? <IconEyeOff className="w-4 h-4" /> : <IconEye className="w-4 h-4" />}
              </button>
            </div>

            {/* Strength Meter */}
            <div className="mt-2.5 space-y-1.5" aria-live="polite">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-500 dark:text-slate-400 font-medium">
                  Password strength
                </span>
                <span className={`font-semibold ${newPassword ? policy.textColor : 'text-slate-400'}`}>
                  {newPassword ? policy.label : 'Enter password'}
                </span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-white/10 overflow-hidden">
                <div
                  className={`h-full transition-all duration-300 ${policy.barColor}`}
                  style={{ width: `${policy.widthPct}%` }}
                />
              </div>
            </div>

            {/* Validation Requirements Checklist */}
            <ul className="mt-2.5 grid grid-cols-1 gap-1 text-[11px]">
              {criteriaItems.map((item) => (
                <li
                  key={item.label}
                  className={`flex items-center gap-1.5 ${
                    item.ok
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-slate-500 dark:text-slate-400'
                  }`}
                >
                  <IconCheck
                    className={`w-3.5 h-3.5 shrink-0 ${
                      item.ok ? 'opacity-100' : 'opacity-30'
                    }`}
                  />
                  <span>{item.label}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Confirm New Password */}
          <div>
            <label
              htmlFor="cp-confirm-password"
              className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5"
            >
              Confirm New Password
            </label>
            <div className="relative">
              <IconShieldCheck className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="cp-confirm-password"
                name="confirmPassword"
                type={showConfirm ? 'text' : 'password'}
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                onBlur={() => setTouched((prev) => ({ ...prev, confirm: true }))}
                disabled={submitting}
                placeholder="Re-enter your new password"
                className="w-full h-11 pl-10 pr-11 rounded-xl border border-black/10 dark:border-white/10 bg-slate-50 dark:bg-black/25 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/40 focus:border-emerald-500/50 transition-all"
              />
              <button
                type="button"
                onClick={() => setShowConfirm((prev) => !prev)}
                disabled={submitting}
                aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition-colors"
              >
                {showConfirm ? <IconEyeOff className="w-4 h-4" /> : <IconEye className="w-4 h-4" />}
              </button>
            </div>
            {(touched.confirm || confirmPassword.length > 0) &&
              confirmPassword !== newPassword && (
                <p className="mt-1 text-[11px] text-rose-500">
                  Passwords do not match.
                </p>
              )}
            {passwordsMatch && policy.isValid && (
              <p className="mt-1 text-[11px] text-emerald-600 dark:text-emerald-400">
                Passwords match and meet security requirements.
              </p>
            )}
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-black/5 dark:border-white/10">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-black/5 dark:hover:bg-white/5 transition-colors disabled:opacity-40"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg shadow-emerald-600/20 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {submitting ? (
                <>
                  <IconSpinner className="w-3.5 h-3.5 animate-spin" />
                  Updating Password...
                </>
              ) : (
                'Update Password'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  )
}
