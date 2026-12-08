<script setup lang="ts">
// Aceptar una invitación: nombre, nombre corto para enlaces y clave.
useHead({ title: 'Invitación' })
const route = useRoute()
const token = String(route.query.t ?? '')
const { data: inv, error } = await useFetch('/api/invite', { query: { t: token } })
const form = reactive({ name: '', slug: '', password: '' })
watchEffect(() => { if (inv.value && !form.name) { form.name = inv.value.name; form.slug = inv.value.name.toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 24) } })
const err = ref(''), busy = ref(false)
async function accept() {
  err.value = ''; busy.value = true
  try {
    const r = await $fetch<any>('/api/invite', { method: 'POST', body: { token, ...form } })
    viewProfile(r.slug)
  } catch (e: any) { err.value = e?.data?.statusMessage || 'No se pudo crear el perfil.' } finally { busy.value = false }
}
</script>

<template>
  <main class="wrap" style="max-width: 480px">
    <h1>Crea tu perfil</h1>
    <p v-if="error" class="note err">La invitación no existe o ya se usó.</p>
    <form v-else class="card" @submit.prevent="accept">
      <p class="small muted">Tus mazos, colección y compras son tuyos: solo tú los editas. Todos los perfiles se pueden mirar.</p>
      <label class="field">Nombre<input v-model="form.name" maxlength="40" required></label>
      <label class="field">Nombre corto (para enlaces)<input v-model="form.slug" maxlength="24" pattern="[a-z0-9][a-z0-9\-]{1,23}" required></label>
      <label class="field">Clave (mínimo 8)<input v-model="form.password" type="password" minlength="8" autocomplete="new-password" required></label>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <button class="btn primary" type="submit" :disabled="busy">Crear perfil y entrar</button>
    </form>
  </main>
</template>
