<script setup lang="ts">
defineProps<{ size?: number }>()
</script>

<template>
  <svg :width="size ?? 40" :height="size ?? 40" viewBox="0 0 120 120" role="img" aria-label="Inicio">
    <path d="M60 8 104 22v36c0 28-20 46-44 54C36 104 16 86 16 58V22z" fill="#1F2A44" />
    <rect x="52" y="22" width="16" height="22" rx="4" fill="#E8D9A8" />
    <rect x="76" y="47" width="22" height="16" rx="4" fill="#2F6DB5" />
    <rect x="52" y="72" width="16" height="22" rx="4" fill="#D2502F" />
    <rect x="22" y="47" width="22" height="16" rx="4" fill="#6B5A7E" />
    <path d="M60 48 68 58 60 68 52 58z" fill="#2E8B57" />
  </svg>
</template>
