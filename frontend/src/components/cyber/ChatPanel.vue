<template>
  <div>
    <h2 style="margin-top:0">{{ title || t('chatTitle') }}</h2>
    <p class="muted" style="margin-bottom:10px">{{ hint || t('chatHint') }}</p>
    <label class="cy-field" style="max-width:420px">{{ t('chatWho') }}
      <select v-model="who" @change="msgs = []">
        <option value="analyst">{{ t('analyst') }}</option>
        <option v-for="a in agents" :key="a.id" :value="a.id">{{ a.id }} · {{ a.name }}</option>
      </select>
    </label>
    <div class="cy-chat">
      <div class="msgs" ref="box">
        <div v-for="(m, i) in msgs" :key="i" class="msg" :class="m.role">{{ m.content }}</div>
        <div v-if="busy" class="msg assistant">…</div>
      </div>
      <form @submit.prevent="send">
        <input v-model="text" :placeholder="t('chatPlaceholder')" :disabled="busy" />
        <button class="cy-btn" :disabled="busy || !text.trim()">{{ t('send') }}</button>
      </form>
    </div>
    <ErrorBox :msg="error" />
  </div>
</template>

<script setup>
import { nextTick, ref } from 'vue'
import { t, lang } from '../../i18n'
import { cyberApi } from '../../api/cyber'

const props = defineProps({ simulationId: String, agents: Array, strategy: String, title: String, hint: String })
const who = ref('analyst')
const msgs = ref([])
const text = ref('')
const busy = ref(false)
const error = ref('')
const box = ref(null)

async function send() {
  const q = text.value.trim()
  if (!q) return
  text.value = ''
  error.value = ''
  const history = msgs.value.slice(-10)
  msgs.value.push({ role: 'user', content: q })
  busy.value = true
  try {
    const message = lang.value === 'es' ? q + '\n\n(Responde en español.)' : q
    const r = await cyberApi.chat(props.simulationId, { agent_id: who.value, message, history, strategy: props.strategy })
    msgs.value.push({ role: 'assistant', content: r.data.answer })
  } catch (e) { error.value = e.message } finally {
    busy.value = false
    await nextTick()
    if (box.value) box.value.scrollTop = box.value.scrollHeight
  }
}
</script>
