import axios from 'axios'


export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
})

export async function apiGet(path, config = {}) {
  const response = await apiClient.get(path, config)
  return response.data
}

export async function apiPost(path, payload, config = {}) {
  const response = await apiClient.post(path, payload, config)
  return response.data
}

export async function apiPut(path, payload, config = {}) {
  const response = await apiClient.put(path, payload, config)
  return response.data
}
