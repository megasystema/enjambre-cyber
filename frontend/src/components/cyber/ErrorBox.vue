<template>
  <div v-if="msg" class="cy-err">
    <template v-if="info">
      <b>{{ info.title }}</b> {{ info.fix }}
      <details style="margin-top:6px"><summary class="muted">{{ lang === 'es' ? 'Detalle técnico' : 'Technical detail' }}</summary><span class="mono">{{ msg }}</span></details>
    </template>
    <template v-else>
      {{ msg }}
      <div class="muted" style="margin-top:6px">{{ lang === 'es' ? 'Si no sabes qué hacer: ejecuta `npm run doctor` en la carpeta del proyecto.' : 'Not sure what to do? Run `npm run doctor` in the project folder.' }}</div>
    </template>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { lang } from '../../i18n'
import { explain } from '../../errors'

const props = defineProps({ msg: { type: String, default: '' } })
const info = computed(() => (lang.value, explain(props.msg)))
</script>
