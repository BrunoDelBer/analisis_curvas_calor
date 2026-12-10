<template>
  <div class="theory-stack">
    <section class="card">
      <div class="card-header">
        <div>
          <h1 class="card-title" style="font-size: 1.35rem">
            Referencia Teórica: Curvas de Calibración, Plateau, Calor Latente y Liquidus
          </h1>
          <p class="card-subtitle">
            Resumen operativo de <span class="mono">curvas_de_calibracion.md</span> adaptado al montaje con ESP32 y 2× RTD Pt100 (sustancia y baño María).
          </p>
        </div>
        <NuxtLink to="/" class="btn btn-primary">Volver al análisis interactivo</NuxtLink>
      </div>

      <div class="concept-grid">
        <article class="concept-card" style="border-top-color: var(--accent-plateau)">
          <h3>1. El Plateau (Meseta Térmica)</h3>
          <p>
            Es la zona temporal de la curva <span class="mono">T(t)</span> donde la temperatura permanece prácticamente constante
            (<span class="mono">dT/dt ≈ 0</span>) mientras ocurre el cambio de fase.
          </p>
          <ul>
            <li><strong>En solidificación:</strong> inicia tras la nucleación del primer cristal estable (y la recalescencia si hubo sobreenfriamiento) y termina cuando la sustancia se ha solidificado por completo (<span class="mono">f_s = 1</span>).</li>
            <li><strong>Papel del calor latente:</strong> la energía liberada al formar la red cristalina compensa la pérdida de calor hacia el baño María, sosteniendo la temperatura casi fija.</li>
          </ul>
        </article>

        <article class="concept-card" style="border-top-color: var(--accent-liquidus)">
          <h3>2. Liquidus (T_L) vs. Solidus (T_S)</h3>
          <p>
            El <strong>liquidus</strong> es la temperatura límite por encima de la cual la sustancia es <strong>100 % líquida</strong> en equilibrio.
          </p>
          <ul>
            <li><strong>Durante el calentamiento (fusión):</strong> la fusión empieza en el <em>solidus</em> (<span class="mono">T_S</span>) y termina en el <strong>liquidus (<span class="mono">T_L</span>)</strong>, exactamente cuando <strong>el último cristal desaparece</strong>.</li>
            <li><strong>Durante el enfriamiento (solidificación):</strong> el <strong>liquidus</strong> marca el inicio de equilibrio de solidificación primaria (máximo del plateau tras recalescencia), y el <em>solidus</em> el fin del plateau.</li>
          </ul>
        </article>

        <article class="concept-card" style="border-top-color: var(--accent-bath)">
          <h3>3. Ventaja de los 2× RTD Pt100 con ESP32</h3>
          <p>
            Medir simultáneamente <span class="mono">T_sustancia</span> y <span class="mono">T_baño</span> habilita un análisis térmico diferencial:
          </p>
          <ul>
            <li><strong>Curva diferencial <span class="mono">ΔT = T_sustancia − T_baño</span>:</strong> genera un pico positivo en solidificación (exotérmico) y un valle negativo en fusión (endotérmico) que delata el calor latente con alta sensibilidad.</li>
            <li><strong>Línea base newtoniana real:</strong> modela <span class="mono">dT/dt_base = k·(T_baño − T_sustancia)</span> para calcular la fracción solidificada/fundida (<span class="mono">0 % → 100 %</span>).</li>
          </ul>
        </article>

        <article class="concept-card" style="border-top-color: var(--accent-substance)">
          <h3>4. Uso en Calibración de Sensores Pt100</h3>
          <p>
            Si se conoce la temperatura teórica de cambio de fase de una sustancia de referencia (<span class="mono">T_ref</span>), el punto de <strong>liquidus</strong> del plateau permite cuantificar el sesgo sistemático del Pt100:
          </p>
          <ul>
            <li><strong>Error sistemático:</strong> <span class="mono">e = T_liquidus − T_ref</span>.</li>
            <li><strong>Corrección sugerida (offset):</strong> <span class="mono">offset = −e</span>, aplicable directamente en los parámetros del panel principal.</li>
          </ul>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.theory-stack {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.concept-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 1rem;
}

.concept-card {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-top: 4px solid var(--border-strong);
  border-radius: var(--radius-md);
  padding: 1.1rem 1.2rem;
}

.concept-card h3 {
  margin: 0 0 0.5rem;
  font-size: 1rem;
}

.concept-card p {
  margin: 0 0 0.65rem;
  font-size: 0.88rem;
  color: var(--text-muted);
}

.concept-card ul {
  margin: 0;
  padding-left: 1.15rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  font-size: 0.84rem;
  color: var(--text-muted);
}
</style>
