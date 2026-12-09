<script setup lang="ts">
// Nombre del proyecto en la pestaña: «Página · Manálisis»
useHead({ titleTemplate: (t?: string) => (t && t !== 'Manálisis' ? `${t} · Manálisis` : 'Manálisis') })
</script>

<template>
  <NuxtLayout>
    <NuxtPage />
  </NuxtLayout>
</template>
