<script setup lang="ts">
defineProps<{ size?: number }>()
</script>

<template>
  <svg :width="size ?? 40" :height="size ?? 40" viewBox="0 0 120 120" role="img" aria-label="Inicio">
    <path d="M60 14 98 26v32c0 24-17 40-38 47-21-7-38-23-38-47V26z" fill="#141414" />
    <rect x="52" y="26" width="16" height="22" rx="3" fill="#FFE27A" />
    <rect x="74" y="50" width="22" height="16" rx="3" fill="#1F3BFF" />
    <rect x="52" y="70" width="16" height="22" rx="3" fill="#FF4A1C" />
    <rect x="24" y="50" width="22" height="16" rx="3" fill="#6A2FD6" />
    <path d="M60 50 68 58 60 66 52 58z" fill="#2FA52A" />
  </svg>
</template>
