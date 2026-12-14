import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import ErrorBox from './components/cyber/ErrorBox.vue'

const app = createApp(App)

app.use(router)
app.component('ErrorBox', ErrorBox)

app.mount('#app')
