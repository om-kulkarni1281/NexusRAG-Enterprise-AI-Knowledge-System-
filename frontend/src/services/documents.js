import api from './api'

const MAX_CACHE_ITEMS = 6
const contentCache = new Map()
const fileBlobCache = new Map()

function setBoundedCache(cache, key, value) {
  if (cache.has(key)) {
    cache.delete(key)
  } else if (cache.size >= MAX_CACHE_ITEMS) {
    const oldestKey = cache.keys().next().value
    cache.delete(oldestKey)
  }
  cache.set(key, value)
}

export function clearDocumentCache() {
  contentCache.clear()
  fileBlobCache.clear()
}

export async function getDocumentContent(docIdOrName) {
  const key = String(docIdOrName || '').trim()
  if (key && contentCache.has(key)) {
    return contentCache.get(key)
  }
  const promise = api
    .get(`/documents/${encodeURIComponent(docIdOrName)}/content`)
    .then((response) => response.data)
    .catch((err) => {
      if (key) contentCache.delete(key)
      throw err
    })
  if (key) {
    setBoundedCache(contentCache, key, promise)
  }
  return promise
}

export async function getDocumentFileBlob(docIdOrName) {
  const key = String(docIdOrName || '').trim()
  if (key && fileBlobCache.has(key)) {
    return fileBlobCache.get(key)
  }
  const promise = api
    .get(`/documents/${encodeURIComponent(docIdOrName)}/file`, {
      responseType: 'blob',
    })
    .then((response) => response.data)
    .catch((err) => {
      if (key) fileBlobCache.delete(key)
      throw err
    })
  if (key) {
    setBoundedCache(fileBlobCache, key, promise)
  }
  return promise
}

export function prefetchDocumentFileBlob(docIdOrName) {
  if (!docIdOrName) return
  getDocumentFileBlob(docIdOrName).catch(() => {})
}

export async function getDocumentPdfBlob(docIdOrName) {
  const response = await api.get(`/documents/${encodeURIComponent(docIdOrName)}/pdf`, {
    responseType: 'blob',
  })
  return response.data
}

export async function uploadDocument(file, department = null) {
  const formData = new FormData()
  formData.append('file', file)
  if (department) {
    formData.append('department', department)
  }
  const response = await api.post('/ingest', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })
  clearDocumentCache()
  return response.data
}

export default {
  getDocumentContent,
  getDocumentFileBlob,
  prefetchDocumentFileBlob,
  getDocumentPdfBlob,
  uploadDocument,
  clearDocumentCache,
}

