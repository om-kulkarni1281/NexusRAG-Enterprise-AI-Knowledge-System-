import axios from 'axios'

const baseURL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

const api = axios.create({
  baseURL,
  withCredentials: true,
  timeout: 45000,
})

let refreshPromise = null

function isGuestAuthPath() {
  if (typeof window === 'undefined') return false
  const p = window.location.pathname
  return p === '/login' || p === '/signup' || p === '/admin'
}

function hasCachedSession() {
  try {
    return Boolean(sessionStorage.getItem('nexus_user_session'))
  } catch {
    return false
  }
}

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config
    if (!original) return Promise.reject(err)

    const url = original.url || ''
    // Do not attempt token refresh on public auth actions or refresh endpoint itself
    const isAuthRoute =
      url.includes('/auth/login') ||
      url.includes('/auth/signup') ||
      url.includes('/auth/refresh') ||
      url.includes('/auth/logout') ||
      url.includes('/auth/change-password')

    // On guest routes with no cached session, /auth/me 401 means logged out — avoid redundant /auth/refresh 401
    const skipUnauthMeRefresh =
      url.includes('/auth/me') && isGuestAuthPath() && !hasCachedSession()

    if (err.response?.status === 401 && !original._retry && !isAuthRoute && !skipUnauthMeRefresh) {
      original._retry = true
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(`${baseURL}/auth/refresh`, {}, { withCredentials: true })
            .finally(() => {
              refreshPromise = null
            })
        }
        await refreshPromise
        return api(original)
      } catch {
        return Promise.reject(err)
      }
    }
    return Promise.reject(err)
  }
)

export default api
