<template>
  <!-- Shared layout for the drill (D) and phishing (C) modes: run button, then the report. -->
  <div>
    <div class="cy-card">
      <h2 style="margin-top:0">{{ title }}</h2>
      <p class="lead">{{ desc }}</p>
      <div class="cy-row">
        <label class="cy-field">{{ t('runsLabel') }}<input type="number" :min="minRuns" :max="maxRuns" v-model.number="runs" /></label>
        <label class="cy-check"><input type="checkbox" v-model="useAi" /> {{ aiLabel }}</label>
        <button class="cy-btn" :disabled="busy" @click="go">{{ busy ? t('loading') : buttonLabel }}</button>
      </div>
      <div v-if="error" class="cy-err">{{ error }}</div>
    </div>
    <div v-if="markdown" class="cy-card" style="margin-top:12px"><MarkdownReport :markdown="markdown" /></div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { t } from '../../i18n'
import MarkdownReport from './MarkdownReport.vue'

const props = defineProps({
  title: String, desc: String, aiLabel: String, buttonLabel: String,
  defaultRuns: Number, minRuns: Number, maxRuns: Number, run: Function, load: Function,
})
const emit = defineEmits(['changed'])
const runs = ref(props.defaultRuns)
const useAi = ref(true)
const busy = ref(false)
const error = ref('')
const markdown = ref('')

async function go() {
  busy.value = true
  error.value = ''
  try {
    markdown.value = (await props.run({ runs: runs.value, use_llm: useAi.value })).data.markdown
    emit('changed')
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
;(async () => { try { markdown.value = (await props.load()).data.markdown } catch (e) { /* none yet */ } })()
</script>
