<script setup lang="ts">
// Íconos de trazo simples, propios de la web.
const props = defineProps<{ name: string, size?: number }>()
const PATHS: Record<string, string> = {
  mazos: 'M4 3h12v16H4zM8 21h10a2 2 0 0 0 2-2V7',
  sugerencias: 'M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6',
  coleccion: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4',
  compras: 'M5 7h14l-1.5 12h-11zM9 7a3 3 0 0 1 6 0',
  ajustes: 'M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0M14 4v4M8 10v4M16 16v4',
  analisis: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  edhrec: 'M9 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM17 8a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM3 20c0-3.5 3-6 6-6s6 2.5 6 6M15 20c0-2.5 1.5-4.5 4-4.5',
  cartas: 'M3 4h8v12H3zM13 8h8v12h-8z',
  bitacora: 'M5 4h11l3 3v13H5zM9 10h6M9 14h6',
  historial: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4l3 2',
  ramp: 'M4 20 20 4M12 4h8v8',
  robo: 'M7 4h10v16H7zM11 9h2M10 13h4',
  removal: 'M6 6l12 12M18 6 6 18',
  wipes: 'M3 12c3-4 6-4 9 0s6 4 9 0M3 18c3-4 6-4 9 0s6 4 9 0',
  proteccion: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z',
  tutores: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4',
  counters: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM6 6l12 12',
  prev: 'M15 6l-6 6 6 6',
  next: 'M9 6l6 6-6 6',
  lista: 'M8 6h12M8 12h12M8 18h12M4 6h0M4 12h0M4 18h0',
  tarjeta: 'M4 5h16v14H4z',
}
</script>

<template>
  <svg :width="props.size ?? 16" :height="props.size ?? 16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="PATHS[props.name] ?? ''" />
  </svg>
</template>
