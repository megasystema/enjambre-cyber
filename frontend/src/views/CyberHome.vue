<template>
  <div class="cy">
    <nav class="cy-nav">
      <span class="cy-brand"><img src="/enjambre-favicon-dark.svg" alt="" class="cy-logo" />{{ t('brand') }}</span>
      <div style="display:flex;gap:18px;align-items:center">
        <router-link to="/social">{{ t('home') }}</router-link>
        <LangSwitch />
      </div>
    </nav>
    <div class="cy-banner">{{ t('simBanner') }}</div>
    <div class="cy-main">
      <SetupPanel />
      <h1>{{ t('homeTitle') }}</h1>
      <p class="lead">{{ t('homeDesc') }}</p>
      <div class="cy-grid2">
        <div>
          <div class="cy-card dark" style="margin-bottom:16px">
            <button class="cy-btn orange" :disabled="busy" @click="loadSample">{{ t('tryDemo') }}</button>
            <p style="margin-top:10px;color:#ccc;font-size:.85rem">{{ t('tryDemoHint') }}</p>
          </div>
          <div class="cy-card">
            <h2 style="margin-top:0">{{ t('newTitle') }}</h2>
            <label class="cy-field">{{ t('newName') }}<input type="text" v-model="name" /></label>
            <label class="cy-field">{{ t('newQuestion') }}<textarea rows="2" v-model="question"></textarea></label>
            <label class="cy-field">{{ t('newFiles') }}<input type="file" multiple accept=".pdf,.md,.txt,.markdown" @change="pick" /></label>
            <button class="cy-btn" :disabled="busy || !files.length || !name || !question" @click="build">{{ t('newStart') }}</button>
            <p class="muted" style="margin-top:8px">{{ t('newCost') }}</p>
            <div v-if="stage" style="margin-top:10px">
              <div class="mono">{{ stage }}</div>
              <div class="cy-progress"><div :style="{ width: progress + '%' }"></div></div>
            </div>
          </div>
          <ErrorBox :msg="error" />
        </div>
        <div class="cy-card">
          <h2 style="margin-top:0">{{ t('listTitle') }}</h2>
          <div v-if="!items.length" class="muted">{{ loaded ? t('listEmpty') : t('loading') }}</div>
          <div class="cy-list">
            <div v-for="it in items" :key="it.simulation_id" class="item">
              <div>
                <b>{{ it.name }}</b>
                <div class="muted">{{ it.question }}</div>
                <div style="margin-top:4px">
                  <span class="cy-tag">{{ it.status }}</span>
                  <span v-for="(v, k) in it.has" :key="k" v-show="v" class="cy-tag green">{{ k }}</span>
                  <span class="muted mono">{{ (it.created_at || '').slice(0, 16).replace('T', ' ') }}</span>
                </div>
              </div>
              <router-link :to="`/cyber/${it.simulation_id}`" class="cy-btn ghost" style="text-decoration:none">{{ t('open') }}</router-link>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import './cyber.css'
import { t } from '../i18n'
import { cyberApi, sleep } from '../api/cyber'
import LangSwitch from '../components/cyber/LangSwitch.vue'
import SetupPanel from '../components/cyber/SetupPanel.vue'

const router = useRouter()
const items = ref([]); const loaded = ref(false); const busy = ref(false); const error = ref('')
const name = ref(''); const question = ref(t('newQuestionDefault')); const files = ref([])
const stage = ref(''); const progress = ref(0)

async function refresh() {
  try { items.value = (await cyberApi.list()).data } catch (e) { error.value = e.message } finally { loaded.value = true }
}
const pick = (e) => { files.value = Array.from(e.target.files || []) }

async function loadSample() {
  busy.value = true
  error.value = ''
  try {
    const r = (await cyberApi.sample()).data
    router.push(`/cyber/${r.simulation_id}`)
  } catch (e) { error.value = e.message } finally { busy.value = false }
}

async function build() {
  busy.value = true
  error.value = ''
  try {
    stage.value = t('stepUpload'); progress.value = 5
    const form = new FormData()
    files.value.forEach((f) => form.append('files', f))
    form.append('project_name', name.value)
    form.append('simulation_requirement', question.value)
    form.append('mode', 'cyber')
    const pid = (await cyberApi.ontology(form)).data.project_id
    stage.value = t('stepGraph'); progress.value = 20
    const tid = (await cyberApi.build({ project_id: pid })).data.task_id
    for (;;) {
      await sleep(2500)
      const s = (await cyberApi.task(tid)).data
      progress.value = 20 + Math.round((s.progress || 0) * 0.6)
      if (s.status === 'completed') break
      if (s.status === 'failed') throw new Error(s.error || 'graph build failed')
    }
    stage.value = t('stepPrepare'); progress.value = 85
    const sid = (await cyberApi.create({ project_id: pid })).data.simulation_id
    const ptid = (await cyberApi.prepare({ simulation_id: sid, use_llm_for_profiles: true })).data.task_id
    for (;;) {
      await sleep(2000)
      const s = (await cyberApi.prepareStatus({ task_id: ptid, simulation_id: sid })).data
      if (s.status === 'completed' || s.already_prepared) break
      if (s.status === 'failed') throw new Error(s.error || s.message || 'prepare failed')
    }
    stage.value = t('done'); progress.value = 100
    router.push(`/cyber/${sid}`)
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
refresh()
</script>
