import axios from 'axios'

export const http = axios.create({ baseURL: '/api', timeout: 30000 })

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('dm_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('dm_token')
      if (!location.hash.includes('/login')) location.hash = '#/login'
    }
    return Promise.reject(err)
  },
)

export const api = {
  // 登录接口走 OAuth2 表单，不是 JSON
  login: (username, password) =>
    http.post('/v1/auth/login', new URLSearchParams({ username, password })),

  register: (payload) => http.post('/v1/auth/register', payload),
  me: () => http.get('/v1/auth/me'),

  listKbs: () => http.get('/v1/knowledge-bases'),
  createKb: (payload) => http.post('/v1/knowledge-bases', payload),
  deleteKb: (id) => http.delete(`/v1/knowledge-bases/${id}`),

  listDocs: (kbId) => http.get(`/v1/knowledge-bases/${kbId}/documents`),
  uploadDoc: (kbId, file, onProgress) => {
    const form = new FormData()
    form.append('file', file)
    return http.post(`/v1/knowledge-bases/${kbId}/documents`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (event) => {
        if (onProgress && event.total) {
          onProgress(Math.round((event.loaded / event.total) * 100))
        }
      },
    })
  },
  deleteDoc: (kbId, docId) =>
    http.delete(`/v1/knowledge-bases/${kbId}/documents/${docId}`),
  reprocessDoc: (kbId, docId) =>
    http.post(`/v1/knowledge-bases/${kbId}/documents/${docId}/reprocess`),

  // 非流式问答，留给评测脚本和降级使用
  chat: (kbId, payload) => http.post(`/v1/knowledge-bases/${kbId}/chat`, payload, { timeout: 180000 }),
}

/**
 * 流式问答。EventSource 不支持 POST，所以用 fetch + ReadableStream 手工解析 SSE。
 * 事件顺序：sources → delta... → done
 */
export async function streamChat({ kbId, question, history = [], signal, onEvent }) {
  const token = localStorage.getItem('dm_token')
  const resp = await fetch(`/api/v1/knowledge-bases/${kbId}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ question, history, top_k: 5 }),
    signal,
  })

  if (!resp.ok) {
    const detail = await resp.text()
    throw new Error(`请求失败 ${resp.status}：${detail.slice(0, 200)}`)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    let boundary
    while ((boundary = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)

      const line = block.split('\n').find((item) => item.startsWith('data:'))
      if (!line) continue
      const payload = line.slice(5).trim()
      if (payload === '[DONE]') return
      try {
        onEvent(JSON.parse(payload))
      } catch {
        // 半个 JSON 或心跳行，忽略
      }
    }
  }
}
