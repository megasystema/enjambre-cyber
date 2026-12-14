<template>
  <div>
    <div class="cy-card">
      <div class="cy-row">
        <label class="cy-field">{{ t('runsLabel') }}<input type="number" min="1" max="500" v-model.number="runs" /></label>
        <label class="cy-field">{{ t('roundsLabel') }}<input type="number" min="1" max="60" v-model.number="rounds" /></label>
        <label class="cy-field">{{ t('brainLabel') }}
          <select v-model="brain"><option value="rules">{{ t('brainRules') }}</option><option value="llm">{{ t('brainLlm') }}</option></select>
        </label>
        <button class="cy-btn" :disabled="busy" @click="start()">{{ t('startBatch') }}</button>
      </div>
      <div v-if="busy">
        <div class="mono muted">{{ t('running') }}: {{ st.runs_done || 0 }}/{{ st.runs || runs }} {{ t('runsDone') }}</div>
        <div class="cy-progress"><div :style="{ width: (100 * (st.runs_done || 0) / (st.runs || runs)) + '%' }"></div></div>
      </div>
      <div v-if="error" class="cy-err">{{ error }}</div>
    </div>

    <template v-if="results">
      <h2>{{ t('resultsTitle') }}</h2>
      <div class="cy-grid2">
        <div class="cy-card dark">
          <div class="muted" style="color:#bbb">{{ t('anySuccess') }}</div>
          <div class="cy-stat">{{ results.any_attacker_succeeded.count }}/{{ results.any_attacker_succeeded.of }}</div>
          <div class="mono" style="font-size:.8rem;color:#bbb">{{ [...new Set(Object.values(results.brains || {}))].join(' + ') }} · {{ results.runs }} {{ t('runsLabel').toLowerCase() }} · digest {{ (results.digest || '').slice(0, 12) }}</div>
        </div>
        <div class="cy-card">
          <div class="md"><table>
            <tr><th>{{ t('alerts') }}</th><th>{{ t('raised') }}</th><th>{{ t('seenCol') }}</th></tr>
            <tr v-for="(v, k) in results.alerts.by_source" :key="k"><td>{{ k }}</td><td>{{ v.raised }}</td><td>{{ v.seen }}</td></tr>
          </table></div>
        </div>
      </div>
      <div class="md" style="margin-top:12px"><table>
        <tr><th>{{ t('attackers') }}</th><th>{{ t('goalCol') }}</th><th>{{ t('gotIn') }}</th><th>{{ t('seenCol') }}</th><th>{{ t('avgRound') }}</th></tr>
        <tr v-for="(a, id) in results.attackers" :key="id">
          <td>{{ a.name }} <span class="muted">({{ a.goal }})</span></td>
          <td>{{ a.goal_reached.count }}/{{ a.goal_reached.of }}</td><td>{{ a.got_in.count }}/{{ a.got_in.of }}</td>
          <td>{{ a.seen_by_defenders.count }}/{{ a.seen_by_defenders.of }}</td><td>{{ a.avg_rounds_to_goal ?? '–' }}</td>
        </tr>
      </table></div>

      <h2>{{ t('runPick') }} · {{ t('timeline') }} + {{ t('attackGraph') }}</h2>
      <RunViewer :key="results.digest" :simulation-id="simulationId" :first-seed="results.first_seed" :runs="results.runs"
                 :nodes="graph.nodes" :links="graph.links" :agents="agents" />
    </template>

    <h2>{{ t('reportTitle') }}</h2>
    <div class="cy-card">
      <div class="cy-row">
        <label class="cy-field">{{ t('reportRuns') }}<input type="number" min="5" max="500" v-model.number="reportRuns" /></label>
        <label class="cy-check"><input type="checkbox" v-model="reportAi" /> {{ t('aiSummary') }}</label>
        <button class="cy-btn" :disabled="reportBusy" @click="makeReport">{{ report ? t('remakeReport') : t('makeReport') }}</button>
      </div>
      <div v-if="reportBusy"><div class="muted">{{ t('reportWorking') }}</div>
        <div class="cy-progress"><div :style="{ width: reportProgress + '%' }"></div></div></div>
      <div v-if="reportError" class="cy-err">{{ reportError }}</div>
    </div>
    <div v-if="report" class="cy-card" style="margin-top:12px"><MarkdownReport :markdown="report" /></div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { t } from '../../i18n'
import { cyberApi, sleep } from '../../api/cyber'
import RunViewer from './RunViewer.vue'
import MarkdownReport from './MarkdownReport.vue'

const props = defineProps({ simulationId: String, graph: Object, agents: Array })
const emit = defineEmits(['changed'])
const runs = ref(20); const rounds = ref(12); const brain = ref('rules')
const busy = ref(false); const st = ref({}); const error = ref(''); const results = ref(null)
const report = ref(''); const reportBusy = ref(false); const reportError = ref(''); const reportRuns = ref(50)
const reportAi = ref(true); const reportProgress = ref(0)
let alive = true
onBeforeUnmount(() => { alive = false })

async function loadResults() {
  try { results.value = (await cyberApi.results(props.simulationId)).data } catch (e) { results.value = null }
}
async function loadReport() {
  try {
    const r = (await cyberApi.reportBySim(props.simulationId)).data
    report.value = r.status === 'completed' ? r.markdown_content : ''
  } catch (e) { report.value = '' }
}

async function poll() {
  busy.value = true
  while (alive) {
    const s = (await cyberApi.status(props.simulationId)).data
    st.value = s
    if (s.runner_status !== 'running') {
      if (s.runner_status === 'failed') error.value = s.error
      break
    }
    await sleep(1200)
  }
  busy.value = false
  await loadResults()
  emit('changed')
}

async function start(approve = false) {
  error.value = ''
  try {
    await cyberApi.start(props.simulationId, { runs: runs.value, max_rounds: rounds.value, brain: brain.value, approve_cost: approve })
    poll()
  } catch (e) {
    if (e.status === 402 && e.body && e.body.estimate) {
      const est = e.body.estimate
      if (window.confirm(t('costAsk', { calls: est.max_decisions, usd: est.max_usd_at_gpt_4o_mini_prices }))) return start(true)
      return
    }
    error.value = e.message
  }
}

async function makeReport() {
  reportError.value = ''
  reportBusy.value = true
  reportProgress.value = 2
  try {
    const r = (await cyberApi.reportGenerate({ simulation_id: props.simulationId, force_regenerate: true,
      runs: reportRuns.value, use_llm: reportAi.value })).data
    while (alive) {
      await sleep(2000)
      const s = (await cyberApi.reportStatus({ task_id: r.task_id, simulation_id: props.simulationId })).data
      reportProgress.value = s.progress || reportProgress.value
      if (s.status === 'completed') break
      if (s.status === 'failed') throw new Error(s.error || s.message)
    }
    await loadReport()
    emit('changed')
  } catch (e) { reportError.value = e.message } finally { reportBusy.value = false }
}

;(async () => {
  await loadResults(); await loadReport()
  try { const s = (await cyberApi.status(props.simulationId)).data; if (s.runner_status === 'running') poll() } catch (e) { /* idle */ }
})()
</script>
