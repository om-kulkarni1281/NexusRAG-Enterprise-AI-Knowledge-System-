import api from './api'
import { clearDocumentCache } from './documents'

export async function changePassword({ currentPassword, newPassword, confirmPassword }) {
  const res = await api.post(
    '/auth/change-password',
    {
      current_password: currentPassword,
      new_password: newPassword,
      ...(confirmPassword !== undefined ? { confirm_password: confirmPassword } : {}),
    },
    {
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
      },
    }
  )
  return res.data
}

export async function login(email, password) {
  const res = await api.post('/auth/login', { email, password })
  return res.data
}

export async function signup({ fullName, email, password, department }) {
  const res = await api.post('/auth/signup', {
    full_name: fullName,
    email,
    password,
    department,
  })
  return res.data
}

export async function logout() {
  clearDocumentCache()
  await api.post('/auth/logout')
}

export async function getMe() {
  const res = await api.get('/auth/me')
  return res.data
}

export async function uploadDocument(file) {
  const form = new FormData()
  form.append('file', file)
  const res = await api.post('/ingest', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return res.data
}
