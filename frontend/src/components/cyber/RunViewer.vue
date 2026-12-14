<template>
  <div>
    <div class="cy-row" style="margin-bottom:10px">
      <label class="cy-field" style="margin:0">{{ t('seed') }}
        <select v-model.number="seed" @change="load">
          <option v-for="s in seeds" :key="s" :value="s">{{ s }}</option>
        </select>
      </label>
      <button class="cy-btn ghost" @click="toggle">{{ playing ? t('pause') : t('play') }}</button>
      <input type="range" min="0" :max="Math.max(0, events.length - 1)" v-model.number="step" style="flex:1;min-width:200px" />
      <span class="mono muted">{{ t('step') }} {{ step + 1 }}/{{ events.length }}</span>
    </div>
    <div v-if="error" class="cy-err">{{ error }}</div>
    <div class="cy-split">
      <div class="cy-timeline" ref="tl">
        <div v-for="(e, i) in events" :key="i" class="ev" :class="[e.team, { on: i === step, future: i > step }]"
             @click="step = i" :ref="(el) => { if (i === step) cur = el }">
          <span class="t">{{ e.time }}</span>
          <span>
            <b class="who">{{ agentName(e.actor) }}</b> · {{ e.kind }}
            <template v-if="e.technique"> · <a :href="mitre(e.technique)" target="_blank" rel="noopener">{{ e.technique }}</a> {{ e.technique_name }}</template>
            <template v-if="e.target_name"> → {{ e.target_name }}</template>
            <span v-if="e.success === true" class="cy-tag green">✓</span><span v-else-if="e.success === false" class="cy-tag red">✗</span>
            <div v-if="e.note" class="muted">{{ e.note }}</div>
          </span>
        </div>
      </div>
      <GraphView :nodes="nodes" :links="links" :compromised="state.compromised" :contained="state.contained"
                 :target="state.target" :show-state="true" :hide-types="['Weakness', 'Control', 'Detection', 'ThreatActor']" />
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch, nextTick } from 'vue'
import { t } from '../../i18n'
import { cyberApi } from '../../api/cyber'
import GraphView from './GraphView.vue'

const props = defineProps({ simulationId: String, firstSeed: Number, runs: Number, nodes: Array, links: Array, agents: Array })
const seeds = computed(() => Array.from({ length: props.runs || 0 }, (_, i) => (props.firstSeed || 1) + i))
const seed = ref(props.firstSeed || 1)
const events = ref([])
const step = ref(0)
const error = ref('')
const playing = ref(false)
const cur = ref(null)
let timer = null
const CONTAIN = new Set(['isolate_host', 'disable_account', 'block_access', 'reset_credentials', 'patch'])

const mitre = (tid) => `https://attack.mitre.org/techniques/${tid.replace('.', '/')}/`
const agentName = (id) => (props.agents || []).find((a) => a.id === id)?.name || id

async function load() {
  error.value = ''
  try {
    const r = await cyberApi.run(props.simulationId, seed.value)
    events.value = r.data.events || []
    step.value = Math.max(0, events.value.length - 1)
  } catch (e) { error.value = e.message }
}

const state = computed(() => {
  const compromised = new Set()
  const contained = new Set()
  let target = ''
  events.value.slice(0, step.value + 1).forEach((e) => {
    if (e.team === 'red' && e.success && e.target) compromised.add(e.target)
    if (e.team === 'blue' && e.success !== false && CONTAIN.has(e.kind) && e.target) contained.add(e.target)
  })
  const last = events.value[step.value]
  if (last && last.target) target = last.target
  return { compromised, contained, target }
})

function toggle() {
  playing.value = !playing.value
  clearInterval(timer)
  if (playing.value) {
    if (step.value >= events.value.length - 1) step.value = 0
    timer = setInterval(() => {
      if (step.value < events.value.length - 1) step.value++
      else { playing.value = false; clearInterval(timer) }
    }, 700)
  }
}
watch(step, async () => { await nextTick(); cur.value && cur.value.scrollIntoView && cur.value.scrollIntoView({ block: 'nearest' }) })
onBeforeUnmount(() => clearInterval(timer))
load()
</script>
