<script setup lang="ts">
// Cloudflare Access protege esta ruta: llegar aquí significa haber iniciado sesión.
useHead({ title: 'Entrar para editar' })
const { data: me, refresh } = useMe()
onMounted(() => refresh())
</script>

<template>
  <main class="wrap" style="max-width: 560px">
    <h1>Edición</h1>
    <p v-if="me?.admin" class="note ok">Sesión iniciada como {{ me.email }}. Ya puedes actualizar mazos, escribir en la bitácora y responder sugerencias.</p>
    <p v-else class="note warn">No se reconoce tu sesión. Revisa que Cloudflare Access esté configurado para /editar y /api/admin, y que tu correo sea el de ALLOWED_EMAIL.</p>
    <NuxtLink to="/" class="btn primary" style="align-self: flex-start">Ir a mis mazos</NuxtLink>
  </main>
</template>
