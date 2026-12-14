<template>
  <div>
    <div class="cy-report-bar">
      <span class="muted">{{ note }}</span>
      <button v-if="markdown" class="cy-btn ghost" :disabled="busy" @click="toggle">
        {{ busy ? t('translating') : showing === 'es' ? t('showEnglish') : t('showSpanish') }}
      </button>
    </div>
    <div v-if="error" class="cy-err">{{ error }}</div>
    <div class="md" v-html="html"></div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { t, lang } from '../../i18n'
import { renderMarkdown } from '../../utils_markdown'
import { cyberApi } from '../../api/cyber'

const props = defineProps({ markdown: { type: String, default: '' }, note: { type: String, default: '' } })
const showing = ref('en')
const spanish = ref('')
const busy = ref(false)
const error = ref('')

watch(() => props.markdown, () => { spanish.value = ''; showing.value = 'en'; if (lang.value === 'es') translate() })
watch(lang, (l) => { if (l === 'es' && props.markdown && showing.value === 'en' && !spanish.value) translate() })

async function translate() {
  if (!props.markdown) return
  if (spanish.value) { showing.value = 'es'; return }
  busy.value = true
  error.value = ''
  try {
    const r = await cyberApi.translate(props.markdown)
    spanish.value = r.data.markdown
    showing.value = 'es'
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

function toggle() {
  if (showing.value === 'es') showing.value = 'en'
  else translate()
}

const html = computed(() => renderMarkdown(showing.value === 'es' && spanish.value ? spanish.value : props.markdown))
if (lang.value === 'es' && props.markdown) translate()
</script>
