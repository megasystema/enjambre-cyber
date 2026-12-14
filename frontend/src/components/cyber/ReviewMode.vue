<template>
  <div>
    <div class="cy-card">
      <h2 style="margin-top:0">{{ t('reviewTitle') }}</h2>
      <p class="lead">{{ t('reviewDesc') }}</p>
      <label class="cy-field">{{ t('reviewPath') }}<input type="text" v-model="path" placeholder="D:\code\my-app" /></label>
      <div class="cy-row">
        <label class="cy-check"><input type="checkbox" v-model="useAi" /> {{ t('reviewAi') }}</label>
        <button class="cy-btn ghost" @click="useSample">{{ t('samplePath') }}</button>
        <button class="cy-btn" :disabled="busy || !path" @click="go()">{{ busy ? t('loading') : t('runReview') }}</button>
      </div>
      <div v-if="roots.length" class="muted">{{ t('allowedRoots') }}: <span class="mono">{{ roots.join(' ; ') }}</span></div>
      <div v-if="error" class="cy-err">{{ error }}</div>
    </div>
    <div v-if="markdown" class="cy-card" style="margin-top:12px"><MarkdownReport :markdown="markdown" /></div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { t } from '../../i18n'
import { cyberApi } from '../../api/cyber'
import MarkdownReport from './MarkdownReport.vue'

const path = ref('')
const useAi = ref(true)
const busy = ref(false)
const error = ref('')
const markdown = ref('')
const roots = ref([])

async function go(approve = false) {
  busy.value = true
  error.value = ''
  try {
    markdown.value = (await cyberApi.review({ path: path.value, use_llm: useAi.value, approve_cost: approve })).data.markdown
  } catch (e) {
    if (e.body && e.body.allowed_roots) roots.value = e.body.allowed_roots
    if (e.status === 402 && e.body && e.body.estimate) {
      const est = e.body.estimate
      busy.value = false
      if (window.confirm(t('reviewCostAsk', { usd: est.max_usd_at_gpt_4o_mini_prices, files: est.files }))) return go(true)
      return
    }
    error.value = e.message
  } finally { busy.value = false }
}

async function useSample() {
  // Ask the server for its allowed roots (an empty path answers with them), then point at the sample shop.
  try { await cyberApi.review({ path: '' }) } catch (e) { if (e.body && e.body.allowed_roots) roots.value = e.body.allowed_roots }
  const root = roots.value[0] || ''
  const sep = root.includes('\\') ? '\\' : '/'
  path.value = root ? `${root}${sep}ferreteria-norte${sep}sample-webshop` : ''
}
</script>
