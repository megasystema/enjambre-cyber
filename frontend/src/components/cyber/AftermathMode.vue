<template>
  <!-- Mode E: breach aftermath. A simulated local social network reacts to the incident, once per company answer. -->
  <div>
    <div class="cy-card">
      <h2 style="margin-top:0">{{ L('Breach aftermath: what happens online', 'Después del ataque: qué pasa en redes') }}</h2>
      <p class="lead">{{ L(
        'Customers, staff, a journalist, a regulator, a competitor, a security researcher, a neighbourhood page and the attacker react on a made-up social network for about two days. The same people and the same dice are played once for each way the company can answer, so you can compare them.',
        'Clientes, empleados, una periodista, un regulador, la competencia, un investigador de seguridad, una página del barrio y el atacante reaccionan en una red social inventada durante unos dos días. Las mismas personas y los mismos dados se juegan una vez por cada forma en que la empresa puede responder, para compararlas.') }}</p>
      <div class="cy-row">
        <label class="cy-field">{{ L('Incident', 'Incidente') }}
          <select v-model="scenario">
            <option value="auto">{{ L('Most likely, from the attack runs', 'El más probable, según las corridas de ataque') }}</option>
            <option v-for="(s, k) in (opts && opts.scenarios) || {}" :key="k" :value="k">
              {{ s.title[lang] }}{{ s.rate_in_attack_runs != null ? ` (${Math.round(s.rate_in_attack_runs * 100)}% ${L('of attack runs', 'de las corridas')})` : '' }}
            </option>
          </select>
        </label>
        <label class="cy-field">{{ L('Agents', 'Agentes') }}<input type="number" min="20" max="100" v-model.number="agents" style="width:90px" /></label>
        <label class="cy-field" :title="L('Same seed, same dice. Change it to check that a result holds.', 'Misma semilla, mismos dados. Cámbiela para comprobar que un resultado se mantiene.')">{{ L('Seed', 'Semilla') }}<input type="number" min="0" v-model.number="seed" style="width:90px" /></label>
        <label class="cy-field">{{ L('Decisions by', 'Decisiones por') }}
          <select v-model="useAi">
            <option :value="false">{{ L('rules (free, repeatable)', 'reglas (gratis, repetible)') }}</option>
            <option :value="true">{{ L('AI: each agent writes its own posts (costs money)', 'IA: cada agente escribe sus publicaciones (cuesta dinero)') }}</option>
          </select>
        </label>
      </div>
      <div class="cy-row" style="margin-top:4px">
        <span class="muted" style="margin-bottom:10px">{{ L("Company's answers to compare:", 'Respuestas de la empresa a comparar:') }}</span>
        <label v-for="(title, k) in strategyTitles" :key="k" class="cy-check">
          <input type="checkbox" :value="k" v-model="picked" /> {{ title[lang] }}
        </label>
        <button class="cy-btn orange" :disabled="busy || !picked.length" @click="start(false)">
          {{ busy ? L('Running…', 'Ejecutando…') : L('Run the aftermath', 'Simular el después') }}
        </button>
      </div>
      <div v-if="busy && st" style="margin-top:6px">
        <div class="mono">{{ st.done }}/{{ st.total }} {{ L('rounds of 4 hours', 'rondas de 4 horas') }}<span v-if="st.brain === 'llm'"> · {{ st.llm_calls }} {{ L('AI calls', 'llamadas a la IA') }}</span></div>
        <div class="cy-progress"><div :style="{ width: (100 * st.done / Math.max(1, st.total)) + '%' }"></div></div>
      </div>
      <ErrorBox :msg="error" />
    </div>

    <template v-if="d">
      <div class="cy-card" style="margin-top:12px">
        <div class="cy-tag orange">{{ SIM }}</div>
        <h2 style="margin:8px 0 4px">{{ d.incident.title[d.lang] }} · {{ d.incident.org }}</h2>
        <p class="muted">{{ d.incident.facts[d.lang] }}</p>
        <p style="margin-top:10px;line-height:1.55">{{ d.summary }}</p>
        <p class="muted" style="margin-top:6px">{{ d.cast.length }} {{ L('agents', 'agentes') }} · {{ d.hours }} h ·
          {{ d.brain === 'llm' ? L('decisions by AI', 'decisiones por IA') : L('decisions by rules', 'decisiones por reglas') }}
          <span v-if="d.llm_calls"> · {{ d.llm_calls }} {{ L('AI calls', 'llamadas a la IA') }}</span></p>
      </div>

      <div class="am-cards">
        <div v-for="(s, i) in d.ranking" :key="s" class="cy-card am-card" :class="{ best: i === 0 }">
          <div class="am-head"><b>{{ R(s).title[d.lang] }}</b><span v-if="i === 0" class="cy-tag green">{{ L('best', 'mejor') }}</span>
            <span v-else-if="close.includes(s)" class="cy-tag orange" :title="L('Within the noise of one run: run again with another seed', 'Dentro del margen de una corrida: repita con otra semilla')">{{ L('too close to call', 'muy parejo') }}</span></div>
          <div class="am-big" :class="{ bad: R(s).leaving > 0 }">{{ R(s).leaving }}</div>
          <div class="muted">{{ L('of', 'de') }} {{ R(s).customers }} {{ L('customers say they will leave', 'clientes dicen que se irán') }}</div>
          <table class="am-t">
            <tr><td>{{ L('Trust (0-10)', 'Confianza (0-10)') }}</td><td>{{ R(s).customer_trust_start }} → <b>{{ R(s).customer_trust_end }}</b></td></tr>
            <tr><td>{{ L('Customers who heard', 'Clientes enterados') }}</td><td>{{ R(s).heard }}/{{ R(s).customers }}</td></tr>
            <tr><td>{{ L('Rumour posts', 'Publicaciones con rumores') }}</td><td>{{ R(s).rumour_posts }}</td></tr>
            <tr><td>{{ L('Press stories', 'Notas de prensa') }}</td><td>{{ R(s).press_stories }}</td></tr>
            <tr><td>{{ L('Regulator posts', 'Mensajes del regulador') }}</td><td>{{ R(s).regulator_posts }}</td></tr>
            <tr><td>{{ L('Staff saying "told to keep quiet"', 'Empleados: "nos pidieron callar"') }}</td><td>{{ R(s).staff_saying_hiding }}</td></tr>
          </table>
        </div>
      </div>

      <div class="cy-card" style="margin-top:12px">
        <h3 style="margin-top:0">{{ L('Trust among customers who heard, hour by hour', 'Confianza de los clientes enterados, hora a hora') }}</h3>
        <svg :viewBox="`0 0 ${W} ${H}`" class="am-chart">
          <line v-for="y in yTicks" :key="y" :x1="40" :x2="W - 10" :y1="yOf(y)" :y2="yOf(y)" stroke="#eee" />
          <text v-for="y in yTicks" :key="'t' + y" x="30" :y="yOf(y) + 4" text-anchor="end" font-size="11" fill="#666">{{ y }}</text>
          <text v-for="h in hourTicks" :key="'h' + h" :x="xOf(h)" :y="H - 6" text-anchor="middle" font-size="11" fill="#666">{{ h }}h</text>
          <polyline v-for="(s, i) in d.ranking" :key="'l' + s" :points="line(s)" fill="none" :stroke="COLORS[d.strategies.indexOf(s)]" stroke-width="2.5" />
        </svg>
        <div class="am-legend">
          <span v-for="s in d.ranking" :key="'g' + s"><i :style="{ background: COLORS[d.strategies.indexOf(s)] }"></i>{{ R(s).title[d.lang] }}</span>
        </div>
      </div>

      <div class="cy-split am-split" style="margin-top:12px">
        <div class="cy-card">
          <h3 style="margin-top:0">{{ L('The feed', 'El muro') }} <span class="cy-tag orange">{{ SIM }}</span></h3>
          <div class="cy-tabs" style="margin:6px 0 10px">
            <button v-for="s in d.strategies" :key="'f' + s" :class="{ on: feedFor === s }" @click="feedFor = s">{{ R(s).title[d.lang] }}</button>
          </div>
          <label class="muted">{{ L('Up to hour', 'Hasta la hora') }} {{ upTo }}
            <input type="range" min="0" :max="d.hours - 4" step="4" v-model.number="upTo" style="width:100%" />
          </label>
          <div class="am-feed">
            <div v-for="p in feed" :key="p.id" class="am-post" :class="'k-' + p.kind">
              <div class="am-meta">
                <b>@{{ p.handle }}</b> <span class="cy-tag">{{ kindLabel(p.kind) }}</span>
                <span class="muted">{{ p.hour_label }}</span>
                <span v-if="p.false_claims.length" class="cy-tag red">{{ L('rumour', 'rumor') }}</span>
                <span v-if="p.leaving" class="cy-tag red">{{ L('leaving', 'se va') }}</span>
              </div>
              <div v-if="p.action === 'repost'" class="muted">⟲ {{ L('shared', 'compartió') }} @{{ p.origin_handle }}</div>
              <div v-else-if="p.action === 'reply'" class="muted">↩ {{ L('reply', 'respuesta') }}</div>
              <div class="am-text">{{ p.text }}</div>
              <div class="muted">♥ {{ p.likes }} · ⟲ {{ p.reposts }} · ↩ {{ p.replies }}</div>
            </div>
            <div v-if="!feed.length" class="muted">{{ L('Nothing yet at this hour.', 'Nada todavía a esta hora.') }}</div>
          </div>
        </div>
        <div>
          <div class="cy-card">
            <h3 style="margin-top:0">{{ L('A first statement to adapt', 'Un primer comunicado para adaptar') }}</h3>
            <blockquote class="am-quote">{{ d.statement.text }}</blockquote>
            <button class="cy-btn ghost" @click="copy(d.statement.text)">{{ copied ? L('Copied', 'Copiado') : L('Copy', 'Copiar') }}</button>
            <h4>{{ L('Who to tell, in order', 'A quién avisar, en orden') }}</h4>
            <ol class="am-list"><li v-for="w in d.statement.tell" :key="w">{{ w }}</li></ol>
            <h4>{{ L('Rules for every post', 'Reglas para cada publicación') }}</h4>
            <ul class="am-list"><li v-for="w in d.statement.rules" :key="w">{{ w }}</li></ul>
          </div>
          <div class="cy-card" style="margin-top:12px">
            <ChatPanel :simulation-id="simulationId" :agents="chatAgents" :strategy="feedFor"
                       :title="L('Ask an account why it posted that', 'Pregúntale a una cuenta por qué publicó eso')"
                       :hint="L('Interview any account from the feed above (the answer it chose to show).', 'Entrevista a cualquier cuenta del muro (en la respuesta elegida arriba).')" />
          </div>
        </div>
      </div>

      <details class="cy-card" style="margin-top:12px">
        <summary><b>{{ L('Full report', 'Informe completo') }}</b></summary>
        <MarkdownReport :markdown="d.markdown" />
      </details>
    </template>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref } from 'vue'
import { lang } from '../../i18n'
import { cyberApi, sleep } from '../../api/cyber'
import MarkdownReport from './MarkdownReport.vue'
import ChatPanel from './ChatPanel.vue'

const props = defineProps({ simulationId: String })
const emit = defineEmits(['changed'])
const L = (en, es) => (lang.value === 'es' ? es : en)
const SIM = 'SIMULATION'
const COLORS = ['#c62828', '#1a7f37', '#6a1b9a', '#e65100']
const W = 640; const H = 220

const opts = ref(null); const scenario = ref('auto'); const agents = ref(40); const useAi = ref(false); const seed = ref(1)
const picked = ref(['silence', 'early'])
const busy = ref(false); const st = ref(null); const error = ref(''); const d = ref(null)
const feedFor = ref('silence'); const upTo = ref(44); const copied = ref(false)
let alive = true
onUnmounted(() => { alive = false })

const DEFAULT_TITLES = {
  silence: { en: 'Silence', es: 'Silencio' }, early: { en: 'Early, honest disclosure', es: 'Aviso temprano y honesto' },
  denial: { en: 'Denial', es: 'Negarlo' }, late: { en: 'Late disclosure (day 2)', es: 'Aviso tardío (día 2)' } }
// fixed order (the server's JSON comes back sorted by name)
const strategyTitles = computed(() => Object.fromEntries(Object.keys(DEFAULT_TITLES)
  .map((k) => [k, (opts.value && opts.value.strategies[k]) || DEFAULT_TITLES[k]])))
const R = (s) => d.value.results[s]
// same rule as the report: within 15% of the customers (at least 2) of the best answer is too close to call
const close = computed(() => {
  if (!d.value) return []
  const best = R(d.value.ranking[0]); const m = Math.max(2, Math.round(0.15 * (best.customers || 0)))
  return d.value.ranking.slice(1).filter((s) => R(s).leaving - best.leaving <= m)
})
const KIND = { company: ['company', 'empresa'], staff: ['staff', 'empleado'], customer: ['customer', 'cliente'],
  press: ['press', 'prensa'], regulator: ['regulator', 'regulador'], competitor: ['competitor', 'competencia'],
  researcher: ['researcher', 'investigador'], community: ['community page', 'página del barrio'],
  attacker: ['attacker', 'atacante'], supplier: ['supplier', 'proveedor'] }
const kindLabel = (k) => (KIND[k] ? KIND[k][lang.value === 'es' ? 1 : 0] : k)

const feed = computed(() => {
  if (!d.value || !R(feedFor.value)) return []
  return R(feedFor.value).posts_list.filter((p) => p.hour <= upTo.value).slice().reverse()
})
const chatAgents = computed(() => (d.value ? d.value.cast.filter((a) => a.kind !== 'company')
  .map((a) => ({ id: a.id, name: `@${a.handle} (${kindLabel(a.kind)})` })) : []))
const hourTicks = computed(() => (d.value ? Array.from({ length: d.value.rounds / 2 + 1 }, (_, i) => i * 8).filter((h) => h <= d.value.hours) : []))
const xOf = (h) => 40 + (W - 55) * h / Math.max(4, d.value.hours - 4)
// the scale fits the data (whole numbers, at least 3 points tall) so close answers stay readable
const yRange = computed(() => {
  if (!d.value) return [0, 10]
  const v = d.value.strategies.flatMap((s) => R(s).history.map((h) => h.customer_trust).concat(R(s).customer_trust_start)).filter((x) => x != null)
  let lo = Math.max(0, Math.floor(Math.min(...v)) - 1); let hi = Math.min(10, Math.ceil(Math.max(...v)) + 1)
  if (hi - lo < 3) { lo = Math.max(0, hi - 3); hi = Math.max(hi, lo + 3) }
  return [lo, hi]
})
const yTicks = computed(() => { const [lo, hi] = yRange.value; return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i) })
const yOf = (v) => 10 + (H - 35) * (1 - (v - yRange.value[0]) / Math.max(1, yRange.value[1] - yRange.value[0]))
function line(s) {
  let last = R(s).customer_trust_start ?? 7
  return R(s).history.map((h) => { if (h.customer_trust != null) last = h.customer_trust; return `${xOf(h.hour)},${yOf(last)}` }).join(' ')
}

async function copy(text) {
  try { await navigator.clipboard.writeText(text); copied.value = true; setTimeout(() => { copied.value = false }, 1500) } catch (e) { /* no clipboard */ }
}

async function load() {
  try {
    d.value = (await cyberApi.getAftermath(props.simulationId)).data
    feedFor.value = d.value.ranking[d.value.ranking.length - 1]
    seed.value = d.value.seed
    upTo.value = d.value.hours - 4
  } catch (e) { /* none yet */ }
}

async function poll() {
  busy.value = true
  while (alive) {
    const s = (await cyberApi.aftermathStatus(props.simulationId)).data
    st.value = s
    if (s.status !== 'running') {
      if (s.status === 'failed' || s.status === 'interrupted') error.value = s.error || L('The run stopped (the backend restarted).', 'La simulación se detuvo (el backend se reinició).')
      break
    }
    await sleep(1200)
  }
  busy.value = false
  await load()
  emit('changed')
}

async function start(approve) {
  error.value = ''
  try {
    await cyberApi.aftermath(props.simulationId, { scenario: scenario.value, agents: agents.value, seed: seed.value, strategies: picked.value,
      use_llm: useAi.value, lang: lang.value, approve_cost: approve })
    poll()
  } catch (e) {
    if (e.status === 402 && e.body && e.body.estimate) {
      const est = e.body.estimate
      const q = L(`The AI will make about ${est.expected_calls} calls (at most ${est.max_calls}): about $${est.expected_usd_at_gpt_4o_mini_prices}, at most $${est.max_usd_at_gpt_4o_mini_prices} with gpt-4o-mini. Go ahead?`,
        `La IA hará unas ${est.expected_calls} llamadas (como máximo ${est.max_calls}): unos $${est.expected_usd_at_gpt_4o_mini_prices}, como máximo $${est.max_usd_at_gpt_4o_mini_prices} con gpt-4o-mini. ¿Continuar?`)
      if (window.confirm(q)) return start(true)
      return
    }
    error.value = e.message
  }
}

;(async () => {
  try { opts.value = (await cyberApi.aftermathOptions(props.simulationId)).data } catch (e) { /* older backend */ }
  const s = (await cyberApi.aftermathStatus(props.simulationId).catch(() => ({ data: {} }))).data
  if (s && s.status === 'running') poll()
  else await load()
})()
</script>

<style scoped>
.am-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 12px; }
.am-card.best { border: 2px solid #1a7f37; }
.am-head { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
.am-big { font-size: 2.4rem; font-weight: 800; font-family: 'JetBrains Mono', monospace; margin-top: 6px; color: #1a7f37; }
.am-big.bad { color: #c62828; }
.am-t { width: 100%; margin-top: 8px; font-size: .85rem; border-collapse: collapse; }
.am-t td { padding: 3px 0; border-top: 1px solid #eee; }
.am-t td:last-child { text-align: right; white-space: nowrap; padding-left: 6px; font-family: 'JetBrains Mono', monospace; }
.am-chart { width: 100%; height: auto; }
.am-legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: .85rem; }
.am-legend i { display: inline-block; width: 14px; height: 4px; margin-right: 6px; vertical-align: middle; }
.am-split { display: grid; grid-template-columns: 1.1fr 1fr; gap: 12px; align-items: start; }
.am-feed { max-height: 620px; overflow-y: auto; margin-top: 8px; }
.am-post { border: 1px solid #ddd; border-left-width: 4px; padding: 8px 10px; margin-bottom: 8px; background: #fff; }
.am-post.k-company { border-left-color: #000; background: #fafafa; }
.am-post.k-attacker { border-left-color: #c62828; }
.am-post.k-press, .am-post.k-regulator { border-left-color: #1565c0; }
.am-post.k-staff { border-left-color: #6a1b9a; }
.am-post.k-customer { border-left-color: #FF4500; }
.am-meta { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.am-text { margin: 4px 0; line-height: 1.45; }
.am-quote { border-left: 4px solid #FF4500; padding: 8px 12px; margin: 8px 0; background: #fff8f0; line-height: 1.5; }
.am-list { margin: 6px 0 0 20px; line-height: 1.6; font-size: .9rem; }
h4 { margin: 14px 0 4px; }
@media (max-width: 900px) { .am-split { grid-template-columns: 1fr; } }
</style>
