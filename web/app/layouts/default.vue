<script setup lang="ts">
const { data: me } = useMe()
const route = useRoute()
const { data: sugg } = useFetch('/api/suggestions', { key: 'nav-sugg', default: () => ({ counts: {} as Record<string, number> }) })
const links = [
  { to: '/', label: 'Mazos', icon: 'mazos' },
  { to: '/sugerencias', label: 'Sugerencias', icon: 'sugerencias' },
  { to: '/coleccion', label: 'Colección', icon: 'coleccion' },
  { to: '/compras', label: 'Compras', icon: 'compras' },
]
const active = (to: string) => (to === '/' ? route.path === '/' || route.path.startsWith('/mazos') : route.path.startsWith(to))
const newCount = computed(() => sugg.value?.counts?.nueva ?? 0)
</script>

<template>
  <div class="shell">
    <header class="top">
      <NuxtLink to="/" class="logo"><AppLogo :size="40" /></NuxtLink>
      <nav class="desk" aria-label="Secciones">
        <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }">
          <Icon :name="l.icon" />{{ l.label }}<span v-if="l.icon === 'sugerencias' && newCount" class="badge">{{ newCount }}</span>
        </NuxtLink>
      </nav>
      <div class="row">
        <NuxtLink v-if="!me?.admin" to="/editar" class="pill">Entrar para editar</NuxtLink>
        <NuxtLink to="/ajustes" class="pill" aria-label="Ajustes"><Icon name="ajustes" /></NuxtLink>
      </div>
    </header>
    <slot />
    <nav class="mob" aria-label="Secciones">
      <NuxtLink v-for="l in links" :key="l.to" :to="l.to" :class="{ on: active(l.to) }"><Icon :name="l.icon" :size="20" />{{ l.label }}</NuxtLink>
    </nav>
  </div>
</template>

<style scoped>
.top { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; padding: 10px clamp(16px, 3vw, 40px); background: var(--sf); border-bottom: 1px solid var(--ln); position: sticky; top: 0; z-index: 5; }
.logo { display: flex; }
.desk { display: flex; gap: 6px; flex: 1 1 auto; flex-wrap: wrap; }
.desk a { display: flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; color: var(--mu); text-decoration: none; }
.desk a.on { background: var(--ink); color: #fff; }
.badge { background: var(--mana-R); color: #fff; border-radius: 999px; padding: 0 7px; font-size: 12px; font-weight: 700; }
.pill { min-height: 40px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--ln); background: var(--sf); color: var(--ink); text-decoration: none; display: flex; align-items: center; gap: 6px; font-size: 14px; }
.mob { display: none; }
@media (max-width: 720px) {
  .desk { display: none; }
  .top { position: static; }
  .mob { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); position: fixed; inset: auto 0 0 0; background: var(--sf); border-top: 1px solid var(--ln); padding: 4px 8px calc(8px + env(safe-area-inset-bottom)); z-index: 5; }
  .mob a { min-height: 52px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; font-size: 12px; color: var(--mu); text-decoration: none; }
  .mob a.on { color: var(--ink); font-weight: 700; }
}
</style>
