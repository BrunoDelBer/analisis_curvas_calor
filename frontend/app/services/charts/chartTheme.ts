import type { ThemeMode } from '~/composables/useTheme'

export interface ChartThemePalette {
  background: string
  axisLabel: string
  axisName: string
  axisLine: string
  splitLineMajor: string
  splitLineMinor: string
  legendText: string
  tooltipBg: string
  tooltipBorder: string
  tooltipText: string
  pointerLine: string
  labelPillBg: string
  plateauFill: string
  plateauBorder: string
  plateauLabel: string
  gapFill: string
  gapBorder: string
  gapLabel: string
  liquidusColor: string
  liquidusLabel: string
  solidusColor: string
  solidusLabel: string
  supercoolColor: string
  supercoolLabel: string
  refLineColor: string
  substanceColor: string
  substanceRawColor: string
  bathColor: string
  bathRawColor: string
  deltaColor: string
  deltaArea: string
  phaseColor: string
  phaseArea: string
  zoomBg: string
  zoomBorder: string
  zoomFiller: string
  zoomText: string
  toolboxIcon: string
}

const LIGHT_PALETTE: ChartThemePalette = {
  background: '#ffffff',
  axisLabel: '#475569',
  axisName: '#334155',
  axisLine: '#cbd5e1',
  splitLineMajor: '#e2e8f0',
  splitLineMinor: '#f1f5f9',
  legendText: '#334155',
  tooltipBg: 'rgba(15, 23, 42, 0.94)',
  tooltipBorder: '#334155',
  tooltipText: '#f8fafc',
  pointerLine: '#64748b',
  labelPillBg: 'rgba(255, 255, 255, 0.92)',
  plateauFill: 'rgba(16, 185, 129, 0.13)',
  plateauBorder: 'rgba(5, 150, 105, 0.42)',
  plateauLabel: '#065f46',
  gapFill: 'rgba(148, 163, 184, 0.16)',
  gapBorder: 'rgba(100, 116, 139, 0.28)',
  gapLabel: '#64748b',
  liquidusColor: '#16a34a',
  liquidusLabel: '#15803d',
  solidusColor: '#7c3aed',
  solidusLabel: '#5b21b6',
  supercoolColor: '#e11d48',
  supercoolLabel: '#be123c',
  refLineColor: '#0f172a',
  substanceColor: '#ea580c',
  substanceRawColor: 'rgba(234, 88, 12, 0.34)',
  bathColor: '#0284c7',
  bathRawColor: 'rgba(2, 132, 199, 0.32)',
  deltaColor: '#7c3aed',
  deltaArea: 'rgba(124, 58, 237, 0.12)',
  phaseColor: '#059669',
  phaseArea: 'rgba(16, 185, 129, 0.16)',
  zoomBg: '#f8fafc',
  zoomBorder: '#cbd5e1',
  zoomFiller: 'rgba(2, 132, 199, 0.14)',
  zoomText: '#475569',
  toolboxIcon: '#475569',
}

const DARK_PALETTE: ChartThemePalette = {
  background: '#111827',
  axisLabel: '#94a3b8',
  axisName: '#cbd5e1',
  axisLine: '#334155',
  splitLineMajor: '#1e293b',
  splitLineMinor: '#172033',
  legendText: '#cbd5e1',
  tooltipBg: 'rgba(2, 6, 23, 0.96)',
  tooltipBorder: '#475569',
  tooltipText: '#f8fafc',
  pointerLine: '#94a3b8',
  labelPillBg: 'rgba(15, 23, 42, 0.92)',
  plateauFill: 'rgba(16, 185, 129, 0.18)',
  plateauBorder: 'rgba(52, 211, 153, 0.5)',
  plateauLabel: '#6ee7b7',
  gapFill: 'rgba(148, 163, 184, 0.14)',
  gapBorder: 'rgba(148, 163, 184, 0.3)',
  gapLabel: '#94a3b8',
  liquidusColor: '#22c55e',
  liquidusLabel: '#86efac',
  solidusColor: '#a78bfa',
  solidusLabel: '#ddd6fe',
  supercoolColor: '#fb7185',
  supercoolLabel: '#fda4af',
  refLineColor: '#e2e8f0',
  substanceColor: '#fb923c',
  substanceRawColor: 'rgba(251, 146, 60, 0.35)',
  bathColor: '#38bdf8',
  bathRawColor: 'rgba(56, 189, 248, 0.32)',
  deltaColor: '#a78bfa',
  deltaArea: 'rgba(167, 139, 250, 0.18)',
  phaseColor: '#34d399',
  phaseArea: 'rgba(52, 211, 153, 0.18)',
  zoomBg: '#0f172a',
  zoomBorder: '#334155',
  zoomFiller: 'rgba(56, 189, 248, 0.18)',
  zoomText: '#94a3b8',
  toolboxIcon: '#cbd5e1',
}

export function getChartThemePalette(theme: ThemeMode): ChartThemePalette {
  return theme === 'dark' ? DARK_PALETTE : LIGHT_PALETTE
}
