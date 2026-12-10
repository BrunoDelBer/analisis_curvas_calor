<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <NuxtLink to="/" class="brand">
          <div class="brand-mark">Pt</div>
          <div>
            <div class="brand-title">Análisis de Temperatura</div>
            <div class="brand-subtitle">Curvas de Calibración · ESP32 + 2× RTD Pt100 (Sustancia y Baño María)</div>
          </div>
        </NuxtLink>

        <nav class="nav-links">
          <NuxtLink to="/" class="nav-link">Análisis Interactivo</NuxtLink>
          <NuxtLink to="/contexto" class="nav-link">Guía: Plateau y Liquidus</NuxtLink>

          <button
            type="button"
            class="btn btn-sm theme-toggle"
            :aria-label="isDark ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'"
            :title="isDark ? 'Cambiar a fondo claro' : 'Cambiar a fondo oscuro'"
            @click="toggleTheme"
          >
            <span>{{ isDark ? '☀' : '☾' }}</span>
            <span>{{ isDark ? 'Claro' : 'Oscuro' }}</span>
          </button>

          <span
            v-if="health"
            class="badge badge-ok mono"
            :title="`API conectada en ${apiBase}`"
          >
            ● Python {{ health.python_version }} · Polars {{ health.polars_version }}
          </span>
          <span
            v-else
            class="badge badge-warn"
            :title="`No se pudo conectar a ${apiBase}`"
          >
            ○ Backend desconectado
          </span>
        </nav>
      </div>
    </header>

    <main class="page-container">
      <NuxtPage />
    </main>

    <footer class="footer">
      Plataforma de Análisis Térmico — Frontend Nuxt 4 + Apache ECharts · Backend Python + Polars + FastAPI
    </footer>
  </div>
</template>

<script setup lang="ts">
import type { HealthResponse } from '~/types/thermal'

const healthGateway = useThermalApi()
const { isDark, toggleTheme, initTheme } = useTheme()
const apiBase = computed(() => healthGateway.baseUrl)
const health = ref<HealthResponse | null>(null)

onMounted(async () => {
  initTheme()
  try {
    health.value = await healthGateway.fetchHealth()
  } catch {
    health.value = null
  }
})
</script>

<style scoped>
.theme-toggle {
  min-width: 84px;
}
</style>
