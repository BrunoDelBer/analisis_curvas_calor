export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  css: ['~/assets/css/main.css'],
  runtimeConfig: {
    public: {
      apiBase: 'http://localhost:8000',
    },
  },
  app: {
    head: {
      title: 'Análisis de Temperatura — Curvas de Calibración (Pt100)',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        {
          name: 'description',
          content:
            'Plataforma interactiva para análisis térmico de curvas de calibración, plateau, calor latente, liquidus y solidus con ESP32 y 2× RTD Pt100.',
        },
      ],
      script: [
        {
          innerHTML:
            "(function(){try{var k='analisis_temperatura_theme';var t=localStorage.getItem(k);if(!t){t=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';}document.documentElement.setAttribute('data-theme',t);document.documentElement.style.colorScheme=t;}catch(e){}})();",
        },
      ],
    },
  },
})
