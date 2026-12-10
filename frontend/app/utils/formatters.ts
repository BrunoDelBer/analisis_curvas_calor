import type { UnprocessableFileErrorPayload } from '~/types/thermal'

export function formatNumber(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  return val.toFixed(digits)
}

export function formatSignedNumber(val: number | null | undefined, digits = 3): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  const sign = val > 0 ? '+' : ''
  return `${sign}${val.toFixed(digits)}`
}

export function formatInt(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '0'
  return Math.round(val).toLocaleString('es-MX')
}

export function extractStructuredApiError(err: unknown): UnprocessableFileErrorPayload {
  if (err && typeof err === 'object') {
    const anyErr = err as {
      data?: Partial<UnprocessableFileErrorPayload> & { detail?: string }
      message?: string
    }
    if (anyErr.data && typeof anyErr.data === 'object') {
      const detail =
        typeof anyErr.data.detail === 'string'
          ? anyErr.data.detail
          : 'No se pudo procesar el archivo seleccionado.'
      const reasons = Array.isArray(anyErr.data.reasons)
        ? anyErr.data.reasons.map(String)
        : [detail]
      const recommendations = Array.isArray(anyErr.data.recommendations)
        ? anyErr.data.recommendations.map(String)
        : []
      return {
        detail,
        reasons,
        recommendations,
        diagnostics: anyErr.data.diagnostics,
      }
    }
    if (anyErr.message) {
      return {
        detail: anyErr.message,
        reasons: [anyErr.message],
        recommendations: [
          'Verifica que el servidor backend FastAPI esté ejecutándose en http://localhost:8000.',
        ],
      }
    }
  }
  return {
    detail: 'Ocurrió un error al comunicarse con el backend de Python/Polars.',
    reasons: ['No se recibió una respuesta válida del servidor.'],
    recommendations: ['Comprueba que uvicorn esté activo en el puerto 8000 e intenta nuevamente.'],
  }
}
