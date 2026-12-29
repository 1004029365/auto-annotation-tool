import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getHealth, getSystemInfo } from '../api/system'
import type { SystemInfo } from '../types/system'

type ConnectionStatus = 'idle' | 'loading' | 'online' | 'error'

export const useSystemStore = defineStore('system', () => {
  const status = ref<ConnectionStatus>('idle')
  const info = ref<SystemInfo | null>(null)
  const error = ref('')

  async function refresh(): Promise<void> {
    if (status.value === 'loading') return
    status.value = 'loading'
    info.value = null
    error.value = ''
    try {
      const [health, systemInfo] = await Promise.all([
        getHealth(),
        getSystemInfo(),
      ])
      if (health.status !== 'ok') throw new Error('健康检查未通过')
      info.value = systemInfo
      status.value = 'online'
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : '未知连接错误'
      error.value = `无法获取后端系统信息：${message}`
      status.value = 'error'
    }
  }

  return { status, info, error, refresh }
})
