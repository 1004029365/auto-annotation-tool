# 前端规范

Vue 3 Composition API + script setup，TypeScript strict，ESLint、Prettier、SCSS。组件、接口和类型用 PascalCase，组合式函数用 useXxx，不随意用 any。业务数据应有接口定义。公共组件与页面分离，请求经 api 层的 Axios，公共业务状态放 Pinia。不能硬编码数据冒充后端；错误和加载状态必须明确。

Konva 画布坐标不可混用原图像素坐标。组件卸载时释放监听、定时器、画布和其他资源；对可能过期的请求按需要取消或忽略。通过统一 test、lint 和 build 脚本验证。
