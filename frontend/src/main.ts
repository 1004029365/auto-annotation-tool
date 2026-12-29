import { ElAlert, ElButton, ElTag } from 'element-plus'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import 'element-plus/es/components/alert/style/css'
import 'element-plus/es/components/button/style/css'
import 'element-plus/es/components/tag/style/css'
import App from './App.vue'
import { router } from './router'
import './styles/main.scss'

createApp(App)
  .use(createPinia())
  .use(router)
  .use(ElAlert)
  .use(ElButton)
  .use(ElTag)
  .mount('#app')
