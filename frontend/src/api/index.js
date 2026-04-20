import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 600000,  // 10分钟
})

export const uploadFile = (userId, file) => {
  const form = new FormData()
  form.append('user_id', userId)
  form.append('file', file)
  return api.post('/kb/upload-file', form)
}

export const uploadText = (userId, content, sourceName = 'manual') =>
  api.post('/kb/upload-text', { user_id: userId, content, source_name: sourceName })

export const getKbStats  = (userId) => api.get(`/kb/stats/${userId}`)
export const deleteKb    = (userId) => api.delete(`/kb/${userId}`)
export const listWebsites = (userId) => api.get(`/websites/${userId}`)

// 生成接口单独设置 10 分钟超时
export const generateWebsite = (userId, requirement) =>
  api.post('/generate', { user_id: userId, requirement }, { timeout: 600000 })
