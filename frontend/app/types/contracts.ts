import type { EChartsOption } from 'echarts'
import type { ThemeMode } from '~/composables/useTheme'
import type {
  AnalysisRequestConfig,
  ExcelInspectResponse,
  HealthResponse,
  SampleFileInfo,
  ThermalAnalysisResponse,
} from '~/types/thermal'

export interface ExcelSourceInput {
  file: File | null
  sampleId: string | null
  datasetId?: string | null
}

// --- ISP: interfaces segregadas de acceso a API ---

export interface HealthGateway {
  fetchHealth(): Promise<HealthResponse>
}

export interface SampleCatalogGateway {
  fetchSamples(): Promise<SampleFileInfo[]>
}

export interface ExcelInspectionGateway {
  inspectExcel(source: ExcelSourceInput, sheetName?: string | null): Promise<ExcelInspectResponse>
}

export interface ThermalAnalysisGateway {
  analyzeExcel(
    source: ExcelSourceInput,
    params: AnalysisRequestConfig
  ): Promise<ThermalAnalysisResponse>
}

export interface ThermalExportGateway {
  exportCsv(
    source: ExcelSourceInput,
    params: AnalysisRequestConfig,
    downloadName: string
  ): Promise<void>
}

export interface ThermalApiGateway
  extends HealthGateway,
    SampleCatalogGateway,
    ExcelInspectionGateway,
    ThermalAnalysisGateway,
    ThermalExportGateway {
  readonly baseUrl: string
}

// --- OCP / LSP: contratos de estrategias de construcción de gráficas ECharts ---

export interface MainChartRenderConfig {
  showRaw: boolean
  breakOnGaps: boolean
  theme: ThemeMode
  isPicking?: boolean
  pickStartTimeS?: number | null
}

export interface MainChartOptionBuilder {
  buildOption(result: ThermalAnalysisResponse, config: MainChartRenderConfig): EChartsOption
}

export type SecondaryChartKey = 'delta' | 'derivative' | 'phase'

export interface SecondaryChartStrategy {
  readonly key: SecondaryChartKey
  readonly label: string
  describe(result: ThermalAnalysisResponse): string
  buildOption(
    result: ThermalAnalysisResponse,
    breakOnGaps?: boolean,
    theme?: ThemeMode,
    pickStartTimeS?: number | null,
    isPicking?: boolean
  ): EChartsOption
}
