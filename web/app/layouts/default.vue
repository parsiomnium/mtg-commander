<script setup lang="ts">
const { cycle, label } = useTheme()
const { data: me } = useMe()
const route = useRoute()
const links = [
  { to: '/', label: 'Mazos' },
  { to: '/sugerencias', label: 'Sugerencias' },
  { to: '/coleccion', label: 'Colección' },
  { to: '/compras', label: 'Compras' },
]
const active = (to: string) => (to === '/' ? route.path === '/' || route.path.startsWith('/mazos') : route.path.startsWith(to))
</script>

<template>
  <div class="shell">
    <header class="top">
      <NuxtLink to="/" class="brand">Mis mazos de Commander</NuxtLink>
      <nav class="desk" aria-label="Secciones">
        <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }">{{ l.label }}</NuxtLink>
      </nav>
      <div class="row">
        <NuxtLink v-if="!me?.admin" to="/editar" external class="btn small-btn">Entrar para editar</NuxtLink>
        <NuxtLink to="/ajustes" class="btn small-btn" aria-label="Ajustes">Ajustes</NuxtLink>
        <button class="btn small-btn" type="button" :aria-label="`Tema: ${label}. Cambiar`" @click="cycle">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
          {{ label }}
        </button>
      </div>
    </header>
    <slot />
    <nav class="mob" aria-label="Secciones">
      <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }">{{ l.label }}</NuxtLink>
    </nav>
  </div>
</template>

<style scoped>
.top { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 16px; padding: 10px clamp(16px, 3vw, 32px); background: var(--sf); border-bottom: 1px solid var(--ln); position: sticky; top: 0; z-index: 5; }
.brand { font-family: var(--display); font-weight: 700; font-size: 18px; color: var(--ink); text-decoration: none; }
.desk { display: flex; gap: 4px; flex: 1 1 auto; flex-wrap: wrap; }
.desk a { padding: 8px 12px; border-radius: 8px; color: var(--mu); text-decoration: none; }
.desk a.on { background: var(--acs); color: var(--ac); font-weight: 600; }
.small-btn { min-height: 40px; padding: 0 12px; font-size: 14px; }
.mob { display: none; }
@media (max-width: 720px) {
  .desk { display: none; }
  .top { position: static; }
  .mob { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); position: fixed; inset: auto 0 0 0; background: var(--sf); border-top: 1px solid var(--ln); padding: 4px 8px calc(8px + env(safe-area-inset-bottom)); z-index: 5; }
  .mob a { min-height: 48px; display: grid; place-items: center; font-size: 13px; color: var(--mu); text-decoration: none; }
  .mob a.on { color: var(--ac); font-weight: 600; }
}
</style>
