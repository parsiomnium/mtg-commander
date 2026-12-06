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
        { name: 'color-scheme', content: 'light dark' },
      ],
      link: [
        { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
        { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
        {
          rel: 'stylesheet',
          href: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap',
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
  devtools: { enabled: false },
})
