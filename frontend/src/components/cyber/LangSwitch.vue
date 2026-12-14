<template>
  <div class="cy-lang" :title="t('language')">
    <button :class="{ on: lang === 'en' }" @click="setLang('en')">EN</button>
    <button :class="{ on: lang === 'es' }" @click="setLang('es')">ES</button>
  </div>
</template>

<script setup>
import { lang, setLang, t } from '../../i18n'
</script>
