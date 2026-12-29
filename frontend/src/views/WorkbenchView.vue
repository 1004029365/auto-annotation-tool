<script setup lang="ts">
import { onMounted } from 'vue'
import { useSystemStore } from '../stores/system'

const system = useSystemStore()
onMounted(() => void system.refresh())
</script>

<template>
  <section aria-labelledby="workbench-title">
    <div class="section-heading">
      <h1 id="workbench-title">工作台</h1>
      <el-button
        :loading="system.status === 'loading'"
        @click="system.refresh()"
      >
        重新检测
      </el-button>
    </div>
    <el-alert
      v-if="system.error"
      type="error"
      :title="system.error"
      :closable="false"
    />
    <p v-else-if="system.status === 'loading'" role="status">
      正在检查后端服务…
    </p>
    <dl v-if="system.info" class="system-info">
      <dt>后端连接</dt>
      <dd><el-tag type="success">已连接</el-tag></dd>
      <dt>Python</dt>
      <dd>{{ system.info.python_version }}</dd>
      <dt>OpenCV</dt>
      <dd>{{ system.info.opencv_version }}</dd>
      <dt>NumPy</dt>
      <dd>{{ system.info.numpy_version }}</dd>
      <dt>SIFT</dt>
      <dd>{{ system.info.sift_available ? '可用' : '不可用' }}</dd>
    </dl>
  </section>
</template>
