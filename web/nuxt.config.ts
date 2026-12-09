// Nuxt en Cloudflare Workers (static assets + SSR), base D1 por binding `DB`.
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  css: ['~/assets/css/main.css'],
  app: {
    head: {
      htmlAttrs: { lang: 'es' },
      title: 'Mis mazos de Commander',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1, viewport-fit=cover' },
        { name: 'color-scheme', content: 'light' },
        { name: 'theme-color', content: '#EDEDE7' },
      ],
      link: [
        { rel: 'icon', type: 'image/svg+xml', href: '/favicon.svg' },
        { rel: 'apple-touch-icon', href: '/favicon.svg' },
        { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
        { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
        {
          rel: 'stylesheet',
          href: 'https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..900&family=Courier+Prime:wght@400;700&display=swap',
        },
      ],
    },
  },
  nitro: {
    preset: 'cloudflare_module',
    cloudflare: { nodeCompat: true },
  },
  typescript: {
    strict: true,
    tsConfig: { compilerOptions: { types: ['@cloudflare/workers-types'] } },
  },
  // Mantiene los datos ya vistos al cambiar de vista (useApi los muestra al tiro y los actualiza por detrás)
  experimental: { purgeCachedData: false },
  devtools: { enabled: false },
})
