import type { ChartThemePalette } from '~/services/charts/chartTheme'
import type { SeriesPoint, TimeGapInfo } from '~/types/thermal'

/**
 * SRP: utilidades compartidas para insertar cortes (null) y bandas de sombreado
 * en gráficas Apache ECharts cuando existen huecos de adquisición (> gapThresholdS).
 */
export function buildGapAwarePoints(
  series: SeriesPoint[],
  pickValue: (p: SeriesPoint) => number,
  gapThresholdS: number,
  breakOnGaps: boolean
): Array<[number, number | null]> {
  const out: Array<[number, number | null]> = []
  for (let i = 0; i < series.length; i++) {
    const curr = series[i]!
    if (breakOnGaps && i > 0) {
      const prev = series[i - 1]!
      if (curr.time_s - prev.time_s > gapThresholdS) {
        out.push([(prev.time_s + curr.time_s) / 2, null])
      }
    }
    out.push([curr.time_s, pickValue(curr)])
  }
  return out
}

export function buildGapMarkAreas(
  gaps: TimeGapInfo[],
  showGaps: boolean,
  palette: ChartThemePalette
): any[] {
  if (!showGaps || !gaps.length) return []
  return gaps.map((g) => [
    {
      name: `Sin datos (${g.duration_s.toFixed(0)}s)`,
      xAxis: g.start_time_s,
      itemStyle: {
        color: palette.gapFill,
        borderColor: palette.gapBorder,
        borderWidth: 1,
        borderType: 'dotted',
      },
      label: {
        show: g.duration_s >= 90,
        color: palette.gapLabel,
        fontSize: 10,
        position: 'insideBottom',
        distance: 6,
      },
    },
    { xAxis: g.end_time_s },
  ])
}
