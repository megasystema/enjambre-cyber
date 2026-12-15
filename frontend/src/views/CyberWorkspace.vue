<template>
  <div class="cy">
    <nav class="cy-nav">
      <span class="cy-brand" @click="$router.push('/cyber')"><img src="/enjambre-favicon-dark.svg" alt="" class="cy-logo" />{{ t('brand') }}</span>
      <div style="display:flex;gap:18px;align-items:center">
        <router-link to="/cyber">← {{ t('back') }}</router-link>
        <LangSwitch />
      </div>
    </nav>
    <div class="cy-banner">{{ t('simBanner') }}</div>
    <div class="cy-main">
      <ErrorBox :msg="error" />
      <template v-if="ov">
        <h1>{{ ov.name }}</h1>
        <div class="muted">{{ t('question') }}: {{ ov.question }} · <span class="mono">{{ simulationId }}</span></div>
        <div class="cy-tabs">
          <button v-for="tb in tabs" :key="tb.id" :class="{ on: tab === tb.id }" @click="tab = tb.id">
            {{ t(tb.label) }}<span v-if="tb.has && ov.has[tb.has]" class="dot"></span>
          </button>
        </div>

        <div v-show="tab === 'overview'">
          <div class="cy-grid2">
            <div>
              <h2 style="margin-top:0">{{ t('attackers') }}</h2>
              <div class="cy-agents">
                <div v-for="a in byTeam('red')" :key="a.id" class="cy-agent red">
                  <b>{{ a.name }}</b> <span class="cy-tag red">{{ a.id }}</span><div class="muted">{{ a.goal }}</div>
                  <div v-if="a.persona" style="margin-top:4px">{{ a.persona }}</div>
                </div>
              </div>
              <h2>{{ t('defenders') }}</h2>
              <div class="cy-agents">
                <div v-for="a in byTeam('blue')" :key="a.id" class="cy-agent blue">
                  <b>{{ a.role_label }}</b> <span class="cy-tag blue">{{ a.id }}</span>
                  <div>{{ a.staffed ? a.name : t('notStaffed') }}</div>
                  <div v-if="a.gap" class="gap">{{ t('gap') }}: {{ a.gap }}</div>
                </div>
              </div>
              <h2>{{ t('staff') }}</h2>
              <div class="cy-agents">
                <div v-for="a in byTeam('staff')" :key="a.id" class="cy-agent staff">
                  <b>{{ a.name }}</b> <span class="cy-tag">{{ a.security_training }}</span>
                </div>
              </div>
            </div>
            <div>
              <h2 style="margin-top:0">{{ t('graphTitle') }}</h2>
              <p class="muted" style="margin-bottom:6px">{{ t('graphHint') }}</p>
              <GraphView :nodes="ov.graph.nodes" :links="ov.graph.links" />
            </div>
          </div>
        </div>
        <AttackMode v-if="seen.attack" v-show="tab === 'attack'" :simulation-id="simulationId" :graph="ov.graph"
                    :agents="ov.agents" @changed="refresh" />
        <SimpleMode v-if="seen.drill" v-show="tab === 'drill'" :title="t('drillTitle')" :desc="t('drillDesc')"
                    :ai-label="t('drillAi')" :button-label="t('runDrill')" :default-runs="20" :min-runs="1" :max-runs="200"
                    :run="(b) => cyberApi.drill(simulationId, b)" :load="() => cyberApi.getDrill(simulationId)" @changed="refresh" />
        <SimpleMode v-if="seen.phish" v-show="tab === 'phish'" :title="t('phishTitle')" :desc="t('phishDesc')"
                    :ai-label="t('phishAi')" :button-label="t('runPhish')" :default-runs="200" :min-runs="10" :max-runs="2000"
                    :run="(b) => cyberApi.phishing(simulationId, b)" :load="() => cyberApi.getPhishing(simulationId)" @changed="refresh" />
        <AftermathMode v-if="seen.aftermath" v-show="tab === 'aftermath'" :simulation-id="simulationId" @changed="refresh" />
        <ReviewMode v-if="seen.review" v-show="tab === 'review'" />
        <ChatPanel v-if="seen.chat" v-show="tab === 'chat'" :simulation-id="simulationId" :agents="ov.agents" />
      </template>
      <div v-else-if="!error" class="muted">{{ t('loading') }}</div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import './cyber.css'
import { t } from '../i18n'
import { cyberApi } from '../api/cyber'
import LangSwitch from '../components/cyber/LangSwitch.vue'
import GraphView from '../components/cyber/GraphView.vue'
import AttackMode from '../components/cyber/AttackMode.vue'
import SimpleMode from '../components/cyber/SimpleMode.vue'
import ReviewMode from '../components/cyber/ReviewMode.vue'
import ChatPanel from '../components/cyber/ChatPanel.vue'
import AftermathMode from '../components/cyber/AftermathMode.vue'

const props = defineProps({ simulationId: String })
const ov = ref(null)
const error = ref('')
const tab = ref(['overview','attack','drill','phish','aftermath','review','chat'].includes(new URLSearchParams(location.search).get('tab')) ? new URLSearchParams(location.search).get('tab') : 'overview')
const seen = reactive({ overview: true, [tab.value]: true })   // mount a mode the first time its tab opens, then keep it
watch(tab, (v) => { seen[v] = true })
const tabs = [
  { id: 'overview', label: 'tabOverview' }, { id: 'attack', label: 'tabAttack', has: 'report' },
  { id: 'drill', label: 'tabDrill', has: 'drill' }, { id: 'phish', label: 'tabPhish', has: 'phishing' },
  { id: 'aftermath', label: 'tabAftermath', has: 'aftermath' }, { id: 'review', label: 'tabReview' }, { id: 'chat', label: 'tabChat' },
]
const byTeam = (team) => (ov.value ? ov.value.agents.filter((a) => a.team === team) : [])

async function refresh() {
  try { ov.value = (await cyberApi.overview(props.simulationId)).data } catch (e) { error.value = e.message }
}
refresh()
</script>
