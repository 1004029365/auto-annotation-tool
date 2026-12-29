<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, RouterView } from 'vue-router'
import { navigation } from '../router'
import { useSystemStore } from '../stores/system'

const system = useSystemStore()
const statusText = computed(
  () =>
    ({
      idle: '尚未检测',
      loading: '正在连接',
      online: '后端已连接',
      error: '后端连接异常',
    })[system.status],
)
</script>

<template>
  <div class="app-layout">
    <header class="title-bar">仪表自动标注工具</header>
    <nav class="side-nav" aria-label="主导航">
      <RouterLink v-for="item in navigation" :key="item.path" :to="item.path">
        {{ item.title }}
      </RouterLink>
    </nav>
    <main class="main-content">
      <RouterView />
    </main>
    <footer class="status-bar" role="status">{{ statusText }}</footer>
  </div>
</template>
