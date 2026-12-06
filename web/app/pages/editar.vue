<script setup lang="ts">
useHead({ title: 'Entrar para editar' })
const { data: me, refresh } = useMe()
const password = ref(''), err = ref(''), busy = ref(false)
async function login() {
  err.value = ''; busy.value = true
  try {
    await $fetch('/api/login', { method: 'POST', body: { password: password.value } })
    password.value = ''
    await refresh()
    await navigateTo('/')
  } catch { err.value = 'Clave incorrecta.' } finally { busy.value = false }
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
      <label class="field">Clave de edición<input v-model="password" type="password" autocomplete="current-password" required></label>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <button class="btn primary" type="submit" :disabled="busy || !password">Entrar</button>
      <p class="small muted">Es la clave que guardaste como CLAVE_EDICION en GitHub. Se recuerda en este dispositivo por un año.</p>
    </form>
  </main>
</template>
