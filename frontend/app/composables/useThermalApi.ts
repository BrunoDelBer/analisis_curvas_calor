import { FetchThermalApiClient } from '~/services/api/fetchThermalApiClient'
import type { ThermalApiGateway } from '~/types/contracts'

/**
 * DIP: Composition Root del cliente API en Nuxt 4.
 * Permite inyectar una implementación alternativa en pruebas o entornos distintos.
 */
export function useThermalApi(customGateway?: ThermalApiGateway): ThermalApiGateway {
  if (customGateway) {
    return customGateway
  }
  const config = useRuntimeConfig()
  return new FetchThermalApiClient(config.public.apiBase)
}
