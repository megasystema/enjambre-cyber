<template>
  <div class="cy-setup" :class="state">
    <span v-if="state === 'loading'" class="muted">{{ L('Checking the setup…', 'Revisando la instalación…') }}</span>
    <template v-else-if="state === 'down'">
      <b>{{ L('The backend is not running.', 'El backend no está en marcha.') }}</b>
      {{ L('In the project folder run', 'En la carpeta del proyecto ejecuta') }} <code>npm run dev</code>
      {{ L('and reload this page. If it is running, look at its window for an error, or run', 'y recarga esta página. Si ya está en marcha, mira su ventana por si hay un error, o ejecuta') }} <code>npm run doctor</code>.
      <button class="cy-btn ghost small" @click="load(false)">{{ L('Check again', 'Revisar otra vez') }}</button>
    </template>
    <template v-else-if="data">
      <div class="row">
        <span v-if="data.status === 'ok'">✓ {{ L('Setup OK', 'Instalación correcta') }} · <span class="mono">{{ data.model }}</span></span>
        <b v-else-if="hasFail">{{ L('Setup check: something must be fixed first', 'Revisión: hay algo que arreglar primero') }}</b>
        <b v-else>{{ L('Setup check: ready, with notes', 'Revisión: listo, con avisos') }}</b>
        <button class="cy-btn ghost small" :disabled="busy" @click="load(true)">
          {{ busy ? L('Testing…', 'Probando…') : L('Test my AI key', 'Probar mi clave de IA') }}
        </button>
      </div>
      <div v-for="c in shown" :key="c.id" class="item">
        <span :class="'lv ' + c.level">{{ c.level === 'fail' ? '✗' : c.level === 'warn' ? '!' : '✓' }}</span>
        <b>{{ lang === 'es' ? (ES_TITLES[c.id] || c.title) : c.title }}</b>: {{ c.detail }}
        <div v-if="c.level !== 'ok' && (lang === 'es' ? c.fix_es : c.fix_en)" class="fix">→ {{ lang === 'es' ? c.fix_es : c.fix_en }}</div>
      </div>
      <div v-if="live" class="muted" style="margin-top:6px">{{ L('The key test only asks your provider for its model list: it costs nothing.', 'La prueba solo le pide a tu proveedor la lista de modelos: no cuesta nada.') }}</div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import axios from 'axios'
import { lang } from '../../i18n'

const base = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5001'
const state = ref('loading'); const data = ref(null); const busy = ref(false); const live = ref(false)
const ES_TITLES = { python: 'Python', env: 'Archivo de ajustes', key: 'Clave de IA', live: 'La clave funciona',
  neo4j: 'Neo4j (base de datos del grafo)', embed: 'Embeddings (solo para tus documentos)' }
const L = (en, es) => (lang.value === 'es' ? es : en)
// After a live test show every result; otherwise only what needs attention.
const shown = computed(() => (data.value ? data.value.checks.filter((c) => live.value || c.level !== 'ok') : []))
const hasFail = computed(() => shown.value.some((c) => c.level === 'fail'))

async function load(withLive) {
  busy.value = withLive
  try {
    const r = await axios.get(`${base}/api/setup/check`, { params: withLive ? { live: 1 } : {}, timeout: 60000 })
    data.value = r.data.data
    live.value = withLive
    state.value = r.data.data.status
  } catch (e) {
    state.value = 'down'
  } finally { busy.value = false }
}
load(false)
</script>

<style scoped>
.cy-setup { border: 1px solid #000; padding: 10px 14px; margin: 0 0 18px; font-size: .9rem; background: #fff; }
.cy-setup.ok { border-color: #2e7d32; }
.cy-setup.warn { border-color: #e65100; background: #fff8f0; }
.cy-setup.fail, .cy-setup.down { border-color: #c62828; background: #fff5f5; }
.cy-setup.loading { border-color: #ccc; }
.row { display: flex; gap: 12px; align-items: center; justify-content: space-between; flex-wrap: wrap; }
.item { margin-top: 8px; }
.fix { margin: 2px 0 0 22px; color: #333; }
.lv { display: inline-block; width: 18px; font-weight: 800; }
.lv.ok { color: #2e7d32; } .lv.warn { color: #e65100; } .lv.fail { color: #c62828; }
.small { padding: 4px 10px; font-size: .8rem; }
code { background: #f1f1f1; padding: 0 4px; }
</style>
