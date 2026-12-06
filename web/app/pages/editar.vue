<script setup lang="ts">
useHead({ title: 'Entrar para editar' })
const { data: me, refresh } = useMe()
const route = useRoute()
const volver = computed(() => { const v = String(route.query.volver ?? ''); return v.startsWith('/') && !v.startsWith('//') ? v : '/' })
const password = ref(''), err = ref(''), busy = ref(false)
async function login() {
  err.value = ''; busy.value = true
  try {
    await $fetch('/api/login', { method: 'POST', body: { password: password.value, create: !me.value?.hasPassword } })
    password.value = ''
    await refresh()
    await navigateTo(volver.value)
  } catch (e: any) { err.value = e?.data?.statusMessage || 'Clave incorrecta.' } finally { busy.value = false }
}
async function logout() {
  await $fetch('/api/login', { method: 'POST', body: { logout: true } })
  await refresh()
}
</script>

<template>
  <main class="wrap" style="max-width: 480px">
    <h1>Edición</h1>
    <template v-if="me?.admin">
      <p class="note ok">Puedes editar en este dispositivo ({{ me.email }}).</p>
      <div class="row">
        <NuxtLink to="/" class="btn primary">Ir a mis mazos</NuxtLink>
        <button class="btn" type="button" @click="logout">Salir</button>
      </div>
    </template>
    <form v-else class="card" @submit.prevent="login">
      <p v-if="!me?.hasPassword" class="note warn">Primera vez: crea tu clave de edición (mínimo 8 caracteres). Solo se puede crear una vez.</p>
      <label class="field">{{ me?.hasPassword ? 'Clave de edición' : 'Nueva clave de edición' }}<input v-model="password" type="password" :autocomplete="me?.hasPassword ? 'current-password' : 'new-password'" required></label>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <button class="btn primary" type="submit" :disabled="busy || !password">{{ me?.hasPassword ? 'Entrar' : 'Crear clave y entrar' }}</button>
      <p class="small muted">Se recuerda en este dispositivo por un año.</p>
    </form>
  </main>
</template>
