<script setup lang="ts">
const { data: me } = useMe()
const route = useRoute()
const { data: sugg } = useFetch('/api/suggestions', { key: 'nav-sugg', default: () => ({ counts: {} as Record<string, number> }) })
const { data: decks } = useFetch('/api/decks', { key: 'nav-decks', default: () => ({ fx: null, decks: [] as any[] }) })
const links = [
  { to: '/', label: 'Mazos', icon: 'mazos' },
  { to: '/sugerencias', label: 'Sugerencias', icon: 'sugerencias' },
  { to: '/coleccion', label: 'Colección', icon: 'coleccion' },
  { to: '/compras', label: 'Compras', icon: 'compras' },
]
const active = (to: string) => (to === '/' ? route.path === '/' || route.path.startsWith('/mazos') : route.path.startsWith(to))
const newCount = computed(() => sugg.value?.counts?.nueva ?? 0)
const total = computed(() => (decks.value?.decks ?? []).reduce((a: number, d: any) => a + (d.clp ?? 0), 0))
</script>

<template>
  <div class="shell">
    <header class="top">
      <NuxtLink to="/" class="logo"><AppLogo :size="36" /></NuxtLink>
      <nav class="desk" aria-label="Secciones">
        <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }">
          {{ l.label }}<span v-if="l.icon === 'sugerencias' && newCount" class="badge">{{ newCount }}</span>
        </NuxtLink>
      </nav>
      <span v-if="total" class="code muted value">Colección {{ fmtClp(total) }}</span>
      <div class="row tools">
        <NuxtLink v-if="!me?.admin" to="/editar" class="code tl">Entrar para editar</NuxtLink>
        <NuxtLink to="/ajustes" class="code tl" aria-label="Ajustes"><Icon name="ajustes" /></NuxtLink>
      </div>
    </header>
    <slot />
    <nav class="mob" aria-label="Secciones">
      <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }"><Icon :name="l.icon" :size="20" />{{ l.label }}</NuxtLink>
    </nav>
  </div>
</template>

<style scoped>
.top { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 28px; padding: 12px clamp(16px, 3.4vw, 44px); background: var(--bg); border-bottom: 1px solid var(--ink); position: sticky; top: 0; z-index: 5; }
.logo { display: flex; }
.desk { display: flex; gap: 26px; flex: 1 1 auto; flex-wrap: wrap; }
.desk a { display: flex; align-items: center; gap: 6px; padding: 6px 0; border-bottom: 3px solid transparent; color: var(--ink); text-decoration: none; font-family: var(--code); font-weight: 700; text-transform: uppercase; letter-spacing: .05em; font-size: 13px; }
.desk a.on { border-color: var(--ink); }
.badge { color: var(--wn); }
.value { white-space: nowrap; }
.tl { display: flex; align-items: center; gap: 6px; min-height: 36px; color: var(--ink); text-decoration: none; }
.mob { display: none; }
@media (max-width: 720px) {
  .desk, .value { display: none; }
  .top { position: static; justify-content: space-between; }
  .mob { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); position: fixed; inset: auto 0 0 0; background: var(--bg); border-top: 1px solid var(--ink); padding: 4px 8px calc(8px + env(safe-area-inset-bottom)); z-index: 5; }
  .mob a { min-height: 52px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; color: var(--mu); text-decoration: none; font-family: var(--code); font-weight: 700; text-transform: uppercase; font-size: 10px; letter-spacing: .04em; }
  .mob a.on { color: var(--ink); }
}
</style>
