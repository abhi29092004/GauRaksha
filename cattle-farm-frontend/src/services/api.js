import axios from 'axios'

export const BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')
const FIRST_AID_TIMEOUT_MS = 150000

const api = axios.create({
  baseURL: BASE_URL,                             // ← change from import.meta.env...
  timeout: 30000,                                // ← change from 15000
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
})

let csrfToken = null
let csrfRequest = null

async function getCsrfToken() {
  if (csrfToken) return csrfToken
  csrfRequest = csrfRequest || api.get('/api/auth/csrf')
    .then(response => {
      csrfToken = response.data.csrf_token
      return csrfToken
    })
    .finally(() => { csrfRequest = null })
  return csrfRequest
}

api.interceptors.request.use(async config => {
  if (['post', 'put', 'patch', 'delete'].includes((config.method || 'get').toLowerCase())) {
    config.headers['X-CSRF-Token'] = await getCsrfToken()
  }
  return config
})

api.interceptors.response.use(
  response => response,
  error => {
    const requestUrl = error.config?.url || ''
    if (
      typeof window !== 'undefined'
      && error.response?.status === 401
      && !requestUrl.includes('/api/auth/signin')
    ) {
      window.dispatchEvent(new Event('gau:session-expired'))
    }
    return Promise.reject(error)
  },
)

export const authAPI = {
  signup: data => api.post('/api/auth/signup', data),
  signin: data => api.post('/api/auth/signin', data),
  signout: async () => {
    const response = await api.post('/api/auth/signout')
    csrfToken = null
    return response
  },
  me: () => api.get('/api/auth/me'),
  updateProfile: data => api.patch('/api/auth/profile', data),
}

export const demoAPI = {
  getStatus: () => api.get('/api/demo/status'),
  loadSampleData: () => api.post('/api/demo/sample-data', {}),
}

// ── Module 1 — Health ────────────────────────────────────────
export const healthAPI = {
  getCattle:      ()       => api.get('/api/health/cattle'),
  createCattle:   (data)   => api.post('/api/health/cattle', data),
  predict:        (data)   => api.post('/api/health/predict', data),
  getRecords:     (id)     => api.get(`/api/health/records/${id}`),
  getAlerts:      ()       => api.get('/api/health/alerts'),
  getDashboard:   ()       => api.get('/api/health/dashboard-stats'),
  getRecentRecords: (limit = 20) => api.get('/api/health/recent-records', { params: { limit } }),
  getMobilityModel: ()     => api.get('/api/health/mobility-model-info'),
  predictMobility: (data)  => api.post('/api/health/mobility-predict', data),
}

// ── Module 2 — Vet ───────────────────────────────────────────
export const vetAPI = {
  firstAid:          (data) => api.post('/api/vet/first-aid', data, { timeout: FIRST_AID_TIMEOUT_MS }),
  getNearbyVets:     (lat, lng, radius_km = 25) => api.post('/api/vet/map', { lat, lng, radius_km }),
  savePrescription:  (id, data) => api.post(`/api/vet/prescription/${id}`, data),
  getConsultations:  (limit = 20) => api.get('/api/vet/consultations', { params: { limit } }),
  createVideoRoom:   () => api.post('/api/vet/video-room', {}),
}

// ── Module 3 — Milk ──────────────────────────────────────────
export const milkAPI = {
  runTest:   (data) => api.post('/api/milk/test', data),
  getTests:  ()     => api.get('/api/milk/tests'),
  getStats:  ()     => api.get('/api/milk/stats'),
  certUrl:   (id)   => `${api.defaults.baseURL}/api/milk/certificate/${id}`,
}

// ── Module 4 — Finance ───────────────────────────────────────
export const financeAPI = {
  recordSale:      (data)   => api.post('/api/finance/milk-sale', data),
  recordExpense:   (data)   => api.post('/api/finance/expense', data),
  getLedger:       ()       => api.get('/api/finance/ledger'),
  getPLReport:     (y, m)   => api.get(`/api/finance/pl-report?year=${y}&month=${m}`),
  getAnimalRank:   ()       => api.get('/api/finance/animal-ranking'),
  getDashboard:    ()       => api.get('/api/finance/dashboard'),
  getBuyers:       ()       => api.get('/api/finance/buyers'),
  addBuyer:        (data)   => api.post('/api/finance/buyers', data),
}

export default api
