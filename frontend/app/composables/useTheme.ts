export type ThemeMode = 'light' | 'dark'

const STORAGE_KEY = 'analisis_temperatura_theme'

/**
 * SRP: gestiona exclusivamente el estado reactivo del tema (claro/oscuro),
 * su persistencia en localStorage y su sincronización con <html data-theme="...">.
 */
export function useTheme() {
  const theme = useState<ThemeMode>('app-theme', () => 'light')
  const isDark = computed(() => theme.value === 'dark')

  function applyDomTheme(mode: ThemeMode) {
    if (import.meta.client) {
      document.documentElement.setAttribute('data-theme', mode)
      document.documentElement.style.colorScheme = mode
    }
  }

  function setTheme(mode: ThemeMode) {
    theme.value = mode
    applyDomTheme(mode)
    if (import.meta.client) {
      try {
        localStorage.setItem(STORAGE_KEY, mode)
      } catch {
        // Ignorar errores de almacenamiento privado
      }
    }
  }

  function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark')
  }

  function initTheme() {
    if (!import.meta.client) return
    let resolved: ThemeMode = 'light'
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved === 'light' || saved === 'dark') {
        resolved = saved
      } else if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
        resolved = 'dark'
      }
    } catch {
      resolved = 'light'
    }
    theme.value = resolved
    applyDomTheme(resolved)
  }

  return {
    theme: readonly(theme),
    isDark,
    setTheme,
    toggleTheme,
    initTheme,
  }
}
