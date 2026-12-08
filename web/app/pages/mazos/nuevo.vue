<script setup lang="ts">
useHead({ title: 'Agregar mazo' })
const text = ref('')
const tier = ref<'principal' | 'secundario'>('secundario')
const preview = ref<any>(null)
const error = ref('')
const busy = ref(false)

async function check() {
  error.value = ''; busy.value = true
  try { preview.value = await adminCall('/api/admin/decks/preview', { body: { text: text.value } }) }
  catch (e: any) { error.value = e.message } finally { busy.value = false }
}
async function save() {
  error.value = ''; busy.value = true
  try {
    const res = await adminCall<any>('/api/admin/decks/save', { body: { text: text.value, tier: tier.value, note: 'Carga inicial' } })
    await navigateTo(`/mazos/${res.deckId}`)
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
</script>

<template>
  <main class="wrap" style="max-width: 760px">
    <NuxtLink to="/" class="small">‹ Mis mazos</NuxtLink>
    <h1>Agregar mazo</h1>
    <p class="muted">En Moxfield: More → Export → copia el texto y pégalo aquí. El comandante va al final, separado por una línea en blanco.</p>
    <label class="field">Lista exportada de Moxfield<textarea v-model="text" rows="12" @input="preview = null" /></label>
    <label class="field">Nivel de prioridad
      <select v-model="tier"><option value="principal">Principal</option><option value="secundario">Secundario</option></select>
    </label>
    <p v-if="error" class="note err" role="alert">{{ error }}</p>
    <div v-if="preview" class="card">
      <p><strong>{{ preview.commanders.join(' & ') }}</strong> · {{ preview.total }}/100 cartas</p>
      <p v-if="Object.keys(preview.renamed ?? {}).length" class="note">Nombre alternativo: <span v-for="(real, alt, k) in preview.renamed" :key="alt">{{ k ? ' · ' : '' }}{{ alt }} = <b>{{ real }}</b></span>. Se guarda con el nombre de reglas.</p>
      <p v-if="preview.notFound.length" class="note warn">Scryfall no reconoce: {{ preview.notFound.join(', ') }}. Revisa cómo están escritas.</p>
      <p v-if="Object.keys(preview.ignored).length" class="small muted">Se ignoran {{ Object.keys(preview.ignored).length }} cartas de Sideboard/Considering.</p>
    </div>
    <div class="row">
      <button class="btn" type="button" :disabled="!text.trim() || busy" @click="check">Revisar</button>
      <button class="btn primary" type="button" :disabled="!preview || busy" @click="save">Guardar mazo</button>
    </div>
  </main>
</template>
