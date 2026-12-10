<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">Tabla de Datos Procesados (Polars)</h2>
        <p class="card-subtitle">
          Mostrando {{ filteredRows.length }} puntos{{ result.downsampled ? ' (muestreados para visualización; el CSV contiene el 100 %)' : '' }}.
          Las filas resaltadas en verde pertenecen al <strong>plateau</strong>.
        </p>
      </div>
      <div class="table-actions">
        <label class="toggle-check">
          <input v-model="onlyPlateau" type="checkbox" />
          <span>Solo zona de Plateau ({{ plateauCount }})</span>
        </label>
        <div class="pager">
          <button type="button" class="btn btn-sm" :disabled="page <= 1" @click="page--">Anterior</button>
          <span class="mono pager-label">{{ page }} / {{ totalPages }}</span>
          <button type="button" class="btn btn-sm" :disabled="page >= totalPages" @click="page++">Siguiente</button>
        </div>
      </div>
    </div>

    <div class="table-wrap">
      <table class="data-table mono">
        <thead>
          <tr>
            <th>Tiempo (s)</th>
            <th>Pt100 Sustancia (°C)</th>
            <th>Sustancia Suav. (°C)</th>
            <th>Pt100 Baño María (°C)</th>
            <th>ΔT (°C)</th>
            <th>dT/dt (°C/min)</th>
            <th>Avance Fase (%)</th>
            <th>Zona</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in pagedRows"
            :key="row.time_s"
            :class="{ 'row-plateau': row.in_plateau }"
          >
            <td>{{ row.time_s.toFixed(1) }}</td>
            <td>{{ row.temp_substance.toFixed(3) }}</td>
            <td>{{ row.temp_substance_smooth.toFixed(3) }}</td>
            <td>{{ row.temp_bath.toFixed(3) }}</td>
            <td>{{ row.delta_t.toFixed(3) }}</td>
            <td>{{ row.dt_dt_c_per_min.toFixed(3) }}</td>
            <td>{{ (row.phase_fraction * 100).toFixed(1) }}%</td>
            <td>
              <span class="badge" :class="row.in_plateau ? 'badge-ok' : 'badge-neutral'">
                {{ row.in_plateau ? 'Plateau' : 'Calor sensible' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { ThermalAnalysisResponse } from '~/types/thermal'

const props = defineProps<{
  result: ThermalAnalysisResponse
}>()

const onlyPlateau = ref(false)
const page = ref(1)
const pageSize = 20

const plateauCount = computed(() => props.result.series.filter((r) => r.in_plateau).length)

const filteredRows = computed(() =>
  onlyPlateau.value ? props.result.series.filter((r) => r.in_plateau) : props.result.series
)

const totalPages = computed(() => Math.max(1, Math.ceil(filteredRows.value.length / pageSize)))

const pagedRows = computed(() => {
  const start = (page.value - 1) * pageSize
  return filteredRows.value.slice(start, start + pageSize)
})

watch([onlyPlateau, () => props.result], () => {
  page.value = 1
})
</script>

<style scoped>
.table-actions {
  display: flex;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
}

.toggle-check {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.82rem;
  color: var(--text-muted);
  cursor: pointer;
}

.pager {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.pager-label {
  font-size: 0.8rem;
  color: var(--text-muted);
}
</style>
