<script setup lang="ts">
useHead({ title: 'Entrar' })
const { data: me, refresh } = useMe()
const route = useRoute()
const volver = computed(() => { const v = String(route.query.volver ?? ''); return v.startsWith('/') && !v.startsWith('//') ? v : '/' })
const userId = ref<number | null>(null)
watchEffect(() => { if (userId.value == null) userId.value = me.value?.viewing?.id ?? me.value?.users?.[0]?.id ?? 1 })
const password = ref(''), err = ref(''), busy = ref(false)
const first = computed(() => !me.value?.hasPassword && userId.value === 1)
async function login() {
  err.value = ''; busy.value = true
  try {
    const r = await $fetch<any>('/api/login', { method: 'POST', body: { userId: userId.value, password: password.value, create: first.value } })
    password.value = ''
    viewProfile(r.slug)
    if (volver.value !== '/') window.location.href = volver.value
  } catch (e: any) { err.value = e?.data?.statusMessage || 'Clave incorrecta.' } finally { busy.value = false }
}
async function logout() {
  await $fetch('/api/login', { method: 'POST', body: { logout: true } })
  await refresh()
}
</script>

<template>
  <main class="wrap" style="max-width: 480px">
    <h1>Entrar</h1>
    <template v-if="me?.user">
      <p class="note ok">Entraste como <b>{{ me.user.name }}</b>. Puedes editar tu perfil y mirar los demás.</p>
      <div class="row">
        <button class="btn primary" type="button" @click="viewProfile(me.user.slug)">Ir a mis mazos</button>
        <button class="btn" type="button" @click="logout">Salir</button>
      </div>
    </template>
    <form v-else class="card" @submit.prevent="login">
      <label v-if="(me?.users?.length ?? 0) > 1" class="field">Perfil
        <select v-model.number="userId"><option v-for="u in me?.users" :key="u.id" :value="u.id">{{ u.name }}</option></select>
      </label>
      <p v-if="first" class="note warn">Primera vez: crea tu clave (mínimo 8 caracteres).</p>
      <label class="field">{{ first ? 'Nueva clave' : 'Clave' }}<input v-model="password" type="password" :autocomplete="first ? 'new-password' : 'current-password'" required></label>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <button class="btn primary" type="submit" :disabled="busy || !password">{{ first ? 'Crear clave y entrar' : 'Entrar' }}</button>
      <p class="small muted">Se recuerda en este dispositivo por un año. Sin entrar puedes mirar todos los perfiles.</p>
    </form>
  </main>
</template>
