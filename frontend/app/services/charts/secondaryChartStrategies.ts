import type { EChartsOption } from 'echarts'
import type { ThemeMode } from '~/composables/useTheme'
import { getChartThemePalette, type ChartThemePalette } from '~/services/charts/chartTheme'
import { buildGapAwarePoints, buildGapMarkAreas } from '~/services/charts/gapSeriesHelper'
import type { SecondaryChartKey, SecondaryChartStrategy } from '~/types/contracts'
import type { ThermalAnalysisResponse } from '~/types/thermal'

function buildSharedMarkAreas(
  result: ThermalAnalysisResponse,
  breakOnGaps: boolean,
  palette: ChartThemePalette
): any {
  const areas: any[] = [...buildGapMarkAreas(result.data_quality.time_gaps, breakOnGaps, palette)]
  const { plateau } = result
  if (plateau.detected && plateau.start_time_s !== null && plateau.end_time_s !== null) {
    areas.push([
      {
        xAxis: plateau.start_time_s,
        itemStyle: { color: palette.plateauFill },
      },
      { xAxis: plateau.end_time_s },
    ])
  }
  return areas.length ? { silent: true, data: areas } : undefined
}

function buildSharedBaseOption(
  palette: ChartThemePalette,
  leftPadding = 62,
  isPicking = false
): Pick<
  EChartsOption,
  'backgroundColor' | 'animationDuration' | 'grid' | 'tooltip' | 'legend' | 'xAxis' | 'dataZoom'
> {
  return {
    backgroundColor: palette.background,
    animationDuration: 260,
    grid: { top: 38, right: 28, bottom: 52, left: leftPadding },
    tooltip: {
      trigger: 'axis',
      backgroundColor: palette.tooltipBg,
      borderColor: palette.tooltipBorder,
      textStyle: { color: palette.tooltipText, fontSize: 12 },
    },
    legend: { top: 4, left: 0, textStyle: { color: palette.legendText } },
    xAxis: {
      type: 'value',
      name: 'Tiempo (s)',
      nameLocation: 'middle',
      nameGap: 26,
      nameTextStyle: { color: palette.axisName },
      min: 'dataMin',
      max: 'dataMax',
      axisLine: { lineStyle: { color: palette.axisLine } },
      axisLabel: { color: palette.axisLabel },
      splitLine: { lineStyle: { color: palette.splitLineMinor } },
    },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, disabled: Boolean(isPicking) },
    ],
  }
}

function buildPickMarkLine(
  pickStartTimeS: number | null | undefined,
  palette: ChartThemePalette
): any[] {
  if (pickStartTimeS === null || pickStartTimeS === undefined) return []
  return [
    {
      name: 'Inicio selección',
      xAxis: pickStartTimeS,
      lineStyle: { color: '#f59e0b', type: 'dashed', width: 2.2 },
      label: {
        formatter: `Clic 1: ${pickStartTimeS.toFixed(1)} s`,
        color: '#d97706',
        fontWeight: 700,
        backgroundColor: palette.labelPillBg,
        padding: [2, 5],
        borderRadius: 4,
      },
    },
  ]
}

/** OCP / LSP: Estrategia 1 — Curva diferencial ΔT = T_sustancia − T_baño */
export class DeltaTChartStrategy implements SecondaryChartStrategy {
  readonly key: SecondaryChartKey = 'delta'
  readonly label = 'Diferencial ΔT (DTA)'

  describe(): string {
    return 'ΔT = T_sustancia − T_baño: el pico exotérmico (+) o valle endotérmico (−) evidencia la liberación o absorción de calor latente respecto al baño María.'
  }

  buildOption(
    result: ThermalAnalysisResponse,
    breakOnGaps = true,
    theme: ThemeMode = 'light',
    pickStartTimeS?: number | null,
    isPicking = false
  ): EChartsOption {
    const palette = getChartThemePalette(theme)
    const dtData = buildGapAwarePoints(
      result.series,
      (p) => p.delta_t,
      result.summary.gap_threshold_s,
      breakOnGaps
    )
    return {
      ...buildSharedBaseOption(palette, 62, isPicking),
      yAxis: {
        type: 'value',
        name: 'ΔT (°C)',
        nameTextStyle: { color: palette.axisName },
        axisLine: { lineStyle: { color: palette.axisLine } },
        axisLabel: { color: palette.axisLabel, formatter: '{value} °C' },
        splitLine: { lineStyle: { color: palette.splitLineMajor, type: 'dashed' } },
      },
      series: [
        {
          name: 'ΔT = T_sustancia − T_baño',
          type: 'line',
          data: dtData,
          connectNulls: !breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.deltaColor, width: 2.3 },
          itemStyle: { color: palette.deltaColor },
          areaStyle: { color: palette.deltaArea },
          markArea: buildSharedMarkAreas(result, breakOnGaps, palette),
          markLine: {
            silent: true,
            symbol: 'none',
            data: [
              { yAxis: 0, lineStyle: { color: palette.pointerLine, type: 'dashed' } },
              ...buildPickMarkLine(pickStartTimeS, palette),
            ],
          },
        },
      ],
    }
  }
}

/** OCP / LSP: Estrategia 2 — Derivada dT/dt y línea base newtoniana */
export class DerivativeChartStrategy implements SecondaryChartStrategy {
  readonly key: SecondaryChartKey = 'derivative'
  readonly label = 'Derivada dT/dt y Línea Base'

  describe(): string {
    return 'dT/dt ≈ 0 identifica el plateau; el área entre dT/dt medida y la línea base newtoniana del baño María cuantifica el calor latente.'
  }

  buildOption(
    result: ThermalAnalysisResponse,
    breakOnGaps = true,
    theme: ThemeMode = 'light',
    pickStartTimeS?: number | null,
    isPicking = false
  ): EChartsOption {
    const palette = getChartThemePalette(theme)
    const gapThresh = result.summary.gap_threshold_s
    const dtDtData = buildGapAwarePoints(
      result.series,
      (p) => p.dt_dt_c_per_min,
      gapThresh,
      breakOnGaps
    )
    const baseData = buildGapAwarePoints(
      result.series,
      (p) => p.baseline_dt_dt_c_per_min,
      gapThresh,
      breakOnGaps
    )
    return {
      ...buildSharedBaseOption(palette, 68, isPicking),
      yAxis: {
        type: 'value',
        name: 'dT/dt (°C/min)',
        nameTextStyle: { color: palette.axisName },
        axisLine: { lineStyle: { color: palette.axisLine } },
        axisLabel: { color: palette.axisLabel },
        splitLine: { lineStyle: { color: palette.splitLineMajor, type: 'dashed' } },
      },
      series: [
        {
          name: 'dT_sustancia / dt',
          type: 'line',
          data: dtDtData,
          connectNulls: !breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.substanceColor, width: 2.2 },
          itemStyle: { color: palette.substanceColor },
          markArea: buildSharedMarkAreas(result, breakOnGaps, palette),
          markLine: {
            silent: true,
            symbol: 'none',
            data: [
              { yAxis: 0, lineStyle: { color: palette.phaseColor, type: 'dashed', width: 1.4 } },
              ...buildPickMarkLine(pickStartTimeS, palette),
            ],
          },
        },
        {
          name: 'Línea base newtoniana (k·(T_baño − T_sust))',
          type: 'line',
          data: baseData,
          connectNulls: !breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.bathColor, width: 1.8, type: 'dashed' },
          itemStyle: { color: palette.bathColor },
        },
      ],
    }
  }
}

/** OCP / LSP: Estrategia 3 — Fracción de fase transformada (0 % -> 100 %) */
export class PhaseFractionChartStrategy implements SecondaryChartStrategy {
  readonly key: SecondaryChartKey = 'phase'
  readonly label = 'Fracción de Fase (%)'

  describe(result: ThermalAnalysisResponse): string {
    return result.summary.mode === 'cooling'
      ? 'Fracción solidificada f_s(t) de 0 % (líquido puro) a 100 % (solidificación completa).'
      : 'Fracción fundida f_L(t) de 0 % (sólido) a 100 % (último cristal desaparece en el liquidus).'
  }

  buildOption(
    result: ThermalAnalysisResponse,
    breakOnGaps = true,
    theme: ThemeMode = 'light',
    pickStartTimeS?: number | null,
    isPicking = false
  ): EChartsOption {
    const palette = getChartThemePalette(theme)
    const phaseData = buildGapAwarePoints(
      result.series,
      (p) => Number((p.phase_fraction * 100).toFixed(2)),
      result.summary.gap_threshold_s,
      breakOnGaps
    )
    const phaseLabel =
      result.summary.mode === 'cooling' ? 'Fracción solidificada f_s (%)' : 'Fracción fundida f_L (%)'
    const pickLines = buildPickMarkLine(pickStartTimeS, palette)

    return {
      ...buildSharedBaseOption(palette, 62, isPicking),
      yAxis: {
        type: 'value',
        name: 'Avance (%)',
        nameTextStyle: { color: palette.axisName },
        min: 0,
        max: 100,
        axisLine: { lineStyle: { color: palette.axisLine } },
        axisLabel: { color: palette.axisLabel, formatter: '{value} %' },
        splitLine: { lineStyle: { color: palette.splitLineMajor, type: 'dashed' } },
      },
      series: [
        {
          name: phaseLabel,
          type: 'line',
          data: phaseData,
          connectNulls: !breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.phaseColor, width: 2.5 },
          itemStyle: { color: palette.phaseColor },
          areaStyle: { color: palette.phaseArea },
          markArea: buildSharedMarkAreas(result, breakOnGaps, palette),
          markLine: pickLines.length ? { silent: true, symbol: 'none', data: pickLines } : undefined,
        },
      ],
    }
  }
}

/** Registro OCP: para agregar una nueva vista basta añadir una estrategia aquí */
export const DEFAULT_SECONDARY_CHART_STRATEGIES: readonly SecondaryChartStrategy[] = [
  new DeltaTChartStrategy(),
  new DerivativeChartStrategy(),
  new PhaseFractionChartStrategy(),
]
