export interface SelectedTimeRange {
  start: number
  end: number
}

/**
 * SRP: gestiona la máquina de estados compartida de selección de intervalo
 * mediante 2 clics sobre las gráficas Apache ECharts (incluye tecla Esc).
 */
export function useChartRangePicker(minSpanS = 2) {
  const isPicking = useState<boolean>('chart-range-picking', () => false)
  const firstPointS = useState<number | null>('chart-range-first-point', () => null)
  const validationMsg = useState<string | null>('chart-range-validation', () => null)

  function startPicking() {
    isPicking.value = true
    firstPointS.value = null
    validationMsg.value = null
  }

  function cancelPicking() {
    isPicking.value = false
    firstPointS.value = null
    validationMsg.value = null
  }

  function togglePicking() {
    if (isPicking.value) {
      cancelPicking()
    } else {
      startPicking()
    }
  }

  function recordClick(timeS: number): SelectedTimeRange | null {
    if (!isPicking.value || !Number.isFinite(timeS)) return null
    const rounded = Math.max(0, Number(timeS.toFixed(1)))

    if (firstPointS.value === null) {
      firstPointS.value = rounded
      validationMsg.value = null
      return null
    }

    const start = Math.min(firstPointS.value, rounded)
    const end = Math.max(firstPointS.value, rounded)

    if (end - start < minSpanS) {
      validationMsg.value = `Elige un segundo punto separado al menos ${minSpanS} s del primero (t₁ = ${firstPointS.value.toFixed(1)} s).`
      return null
    }

    isPicking.value = false
    firstPointS.value = null
    validationMsg.value = null
    return { start, end }
  }

  return {
    isPicking: readonly(isPicking),
    firstPointS: readonly(firstPointS),
    validationMsg: readonly(validationMsg),
    startPicking,
    cancelPicking,
    togglePicking,
    recordClick,
  }
}
