// Modo claro / oscuro con selector. Se recuerda en una cookie para que el servidor pinte el tema correcto.
export function useTheme() {
  const theme = useCookie<'light' | 'dark' | 'system'>('tema', { default: () => 'system', maxAge: 60 * 60 * 24 * 365 })
  useHead(() => ({ htmlAttrs: { 'data-theme': theme.value === 'system' ? undefined : theme.value } }))
  const cycle = () => {
    theme.value = theme.value === 'system' ? 'dark' : theme.value === 'dark' ? 'light' : 'system'
  }
  const label = computed(() => (theme.value === 'dark' ? 'Oscuro' : theme.value === 'light' ? 'Claro' : 'Automático'))
  return { theme, cycle, label }
}
