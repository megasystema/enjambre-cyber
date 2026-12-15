// API calls for the cybersecurity pages. Own axios instance so 402 (cost approval) keeps its estimate.
import axios from 'axios'

const http = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001', timeout: 900000 })

async function call(method, url, data) {
  try {
    const r = await http.request({ method, url, data })
    return r.data
  } catch (e) {
    const body = e.response && e.response.data
    const err = new Error((body && body.error) || e.message)
    err.status = e.response && e.response.status
    err.body = body
    throw err
  }
}

const S = '/api/simulation'
export const cyberApi = {
  list: () => call('get', `${S}/cyber/list`),
  sample: () => call('post', `${S}/cyber/sample`),
  overview: (id) => call('get', `${S}/${id}/cyber/overview`),
  start: (id, body) => call('post', `${S}/${id}/cyber/start`, body),
  status: (id) => call('get', `${S}/${id}/cyber/status`),
  results: (id) => call('get', `${S}/${id}/cyber/results`),
  run: (id, seed) => call('get', `${S}/${id}/cyber/runs/${seed}`),
  chat: (id, body) => call('post', `${S}/${id}/cyber/chat`, body),
  drill: (id, body) => call('post', `${S}/${id}/cyber/drill`, body),
  getDrill: (id) => call('get', `${S}/${id}/cyber/drill`),
  phishing: (id, body) => call('post', `${S}/${id}/cyber/phishing`, body),
  getPhishing: (id) => call('get', `${S}/${id}/cyber/phishing`),
  aftermathOptions: (id) => call('get', `${S}/${id}/cyber/aftermath/options`),
  aftermath: (id, body) => call('post', `${S}/${id}/cyber/aftermath`, body),
  aftermathStatus: (id) => call('get', `${S}/${id}/cyber/aftermath/status`),
  getAftermath: (id) => call('get', `${S}/${id}/cyber/aftermath`),
  review: (body) => call('post', `${S}/cyber/review`, body),
  translate: (markdown) => call('post', `${S}/cyber/translate`, { markdown, lang: 'es' }),
  reportGenerate: (body) => call('post', '/api/report/generate', body),
  reportStatus: (body) => call('post', '/api/report/generate/status', body),
  reportBySim: (id) => call('get', `/api/report/by-simulation/${id}`),
  // new assessment from documents
  ontology: (form) => call('post', '/api/graph/ontology/generate', form),
  build: (body) => call('post', '/api/graph/build', body),
  task: (id) => call('get', `/api/graph/task/${id}`),
  create: (body) => call('post', `${S}/create`, body),
  prepare: (body) => call('post', `${S}/prepare`, body),
  prepareStatus: (body) => call('post', `${S}/prepare/status`, body),
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
