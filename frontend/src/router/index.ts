import { createRouter, createWebHashHistory } from 'vue-router'
import PlaceholderView from '../views/PlaceholderView.vue'
import WorkbenchView from '../views/WorkbenchView.vue'

export const navigation = [
  { path: '/', title: '工作台' },
  { path: '/templates', title: '模板管理' },
  { path: '/images', title: '图片管理' },
  { path: '/auto-annotation', title: '自动标注' },
  { path: '/review', title: '标注审核' },
  { path: '/settings', title: '系统设置' },
]

export const router = createRouter({
  history: createWebHashHistory(),
  routes: navigation.map(({ path, title }) => ({
    path,
    component: path === '/' ? WorkbenchView : PlaceholderView,
    meta: { title },
  })),
})
