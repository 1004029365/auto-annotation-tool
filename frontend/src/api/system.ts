import axios from 'axios'
import type { ApiError, ApiSuccess, Health, SystemInfo } from '../types/system'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 5000,
})

async function loadSystemData<Payload>(endpoint: string): Promise<Payload> {
  const { data } = await client.get<ApiSuccess<Payload> | ApiError>(endpoint)
  if (data?.success !== true || data.data == null) {
    throw new Error(data?.error?.message ?? '后端响应不符合 API 约定')
  }
  return data.data
}

export const getHealth = () => loadSystemData<Health>('/health')
export const getSystemInfo = () => loadSystemData<SystemInfo>('/system/info')
