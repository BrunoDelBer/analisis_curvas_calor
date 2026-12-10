# Análisis de Temperatura — Curvas de Calibración Térmica (ESP32 + 2× RTD Pt100)

Plataforma web interactiva para analizar **curvas de calibración térmica y transiciones de fase** a partir de archivos Excel (`.xlsx`) capturados con una **ESP32** conectada a **dos sensores RTD Pt100**:

- **Pt100 Sustancia (`T_sustancia`):** sumergido en el centro térmico de la muestra.
- **Pt100 Baño María (`T_baño`):** sumergido en el medio térmico que calienta o enfría la sustancia.

El sistema detecta automáticamente el ***plateau* (meseta térmica)** sostenido por el **calor latente**, el **sobreenfriamiento y la recalescencia**, el ***solidus* (`T_S`)**, el ***liquidus* (`T_L`, punto donde desaparece el último cristal al fundir o inicio de equilibrio al solidificar)**, la **curva diferencial (`ΔT = T_sustancia − T_baño`)** y la **fracción de fase transformada (`0 % → 100 %`)**.

---

## Documentación Técnica Incluida

- **[`curvas_de_calibracion.md`](./curvas_de_calibracion.md)** — Documento completo de contexto técnico (fundamentos de calibración ITS-90, Callendar–Van Dusen, balance de calor sensible/latente, *plateau*, *liquidus* vs. *solidus*, ecuación de van 't Hoff, montaje ESP32 + 2× Pt100 y arquitectura del sistema).
- **[`curvas_de_calibracion.pdf`](./curvas_de_calibracion.pdf)** — Versión PDF de 16 páginas compilada con ecuaciones matemáticas vectoriales (KaTeX), tablas y diagramas.

---

## Stack Tecnológico

| Capa | Tecnología | Rol principal |
| :--- | :--- | :--- |
| **Frontend** | **Nuxt 4** + Vue 3 + TypeScript + **Apache ECharts** | Dashboard interactivo, carga *drag & drop* de `.xlsx`, mapeo de columnas, gráficas sincronizadas (`echarts.connect`), exportación PNG y tabla paginada. |
| **Backend** | **Python 3.13** (`>=3.12`) + **Polars** + **SciPy** + **FastAPI** | Lectura rápida de Excel (`fastexcel`/`openpyxl`), limpieza de fallos de Pt100, suavizado/derivadas Savitzky–Golay, detección de *plateau*/*liquidus*/*solidus*, línea base newtoniana y exportación CSV. |
| **Hardware origen** | **ESP32 + 2× RTD Pt100** (ej. módulos MAX31865 SPI) | Registro temporal simultáneo de la sustancia y del baño María exportado a `.xlsx`. |

---

## Arquitectura SOLID del Proyecto

Tanto el backend como el frontend están organizados siguiendo los 5 principios **SOLID** (Responsabilidad Única, Abierto/Cerrado, Sustitución de Liskov, Segregación de Interfaces e Inversión de Dependencias):

```text
Analisis_Temperatura/
├── curvas_de_calibracion.md          # Contexto teórico y técnico completo
├── curvas_de_calibracion.pdf         # Versión PDF lista para consulta/impresión
├── backend/                          # API REST en Python + Polars + FastAPI
│   ├── pyproject.toml
│   ├── Dockerfile                    # Imagen reproducible python:3.13-slim
│   ├── app/
│   │   ├── main.py                   # Ensamble mínimo de FastAPI y CORS
│   │   ├── dependencies.py           # Composition Root (DIP / FastAPI Depends)
│   │   ├── schemas.py                # Modelos Pydantic v2
│   │   ├── api/
│   │   │   └── routes.py             # Controladores HTTP delgados
│   │   ├── domain/
│   │   │   └── interfaces.py         # Protocolos segregados (ISP / DIP)
│   │   ├── infrastructure/
│   │   │   ├── excel_reader.py       # PolarsExcelReader (.xlsx -> DataFrame)
│   │   │   └── sample_repository.py  # Catálogo de muestras en disco
│   │   └── services/
│   │       ├── column_mapper.py      # Detección heurística de columnas y tiempo
│   │       ├── thermal_cleaner.py    # Limpieza y normalización Pt100 en Polars
│   │       ├── signal_processor.py   # Savitzky–Golay, dT/dt, d²T/dt² y régimen
│   │       ├── plateau_detector.py   # Detección de plateau con ambos Pt100
│   │       ├── phase_strategies.py   # Estrategias Cooling/Heating (OCP / LSP)
│   │       ├── latent_heat_estimator.py # Línea base newtoniana y fracción de fase
│   │       ├── calibration_evaluator.py # Error de Pt100 y offset vs. T_ref
│   │       ├── csv_exporter.py       # Exportación CSV desde Polars (OCP)
│   │       └── thermal_pipeline.py   # Orquestador de inspección y análisis
│   ├── scripts/
│   │   └── generate_sample_data.py   # Generador de Excel simulados (ESP32 + 2× Pt100)
│   ├── sample_data/
│   │   ├── enfriamiento_esp32_pt100.xlsx
│   │   └── calentamiento_fusion_esp32_pt100.xlsx
│   └── tests/
│       └── test_thermal_analysis.py  # Pruebas unitarias, SOLID y de API (pytest)
└── frontend/                         # Aplicación web en Nuxt 4 + Apache ECharts
    ├── package.json
    ├── nuxt.config.ts
    └── app/
        ├── app.vue                   # Layout principal y estado del backend
        ├── assets/css/main.css       # Estilos del dashboard científico
        ├── types/
        │   ├── thermal.ts            # Tipos de dominio alineados con la API
        │   └── contracts.ts          # Interfaces segregadas API y gráficas (ISP)
        ├── utils/
        │   └── formatters.ts         # Formateo numérico y manejo de errores
        ├── services/
        │   ├── api/
        │   │   └── fetchThermalApiClient.ts
        │   └── charts/
        │       ├── mainChartBuilder.ts          # Constructor ECharts curva principal
        │       └── secondaryChartStrategies.ts  # Estrategias ΔT, dT/dt y % fase (OCP)
        ├── composables/
        │   ├── useThermalApi.ts      # Fábrica / inyección del cliente API (DIP)
        │   └── useSyncedEChart.ts    # Ciclo de vida y sincronización ECharts
        ├── components/
        │   ├── ExcelUploader.vue
        │   ├── AnalysisControls.vue
        │   ├── MetricCards.vue
        │   ├── ThermalMainChart.vue
        │   ├── SecondaryCharts.vue
        │   └── DataTablePreview.vue
        └── pages/
            ├── index.vue             # Dashboard principal interactivo
            └── contexto.vue          # Guía rápida de plateau, liquidus y Pt100
```

---

## Requisitos Previos

- **Python 3.12+** (probado en **Python 3.13.3**)
- **Node.js 22+** y **npm** (`npm.cmd` en Windows PowerShell si la ejecución de scripts `.ps1` está restringida)

---

## Instalación y Ejecución Local (Windows PowerShell)

### 1. Backend (Python + Polars + FastAPI)

```powershell
cd backend

# Crear entorno virtual (si aún no existe)
python -m venv .venv

# Instalar dependencias y herramientas de desarrollo
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# (Opcional) Regenerar los archivos Excel de ejemplo ESP32 + 2× Pt100
.\.venv\Scripts\python.exe scripts\generate_sample_data.py

# Iniciar servidor API en http://localhost:8000
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

La documentación interactiva OpenAPI/Swagger queda disponible en `http://localhost:8000/docs`.

### 2. Frontend (Nuxt 4 + Apache ECharts)

En una segunda terminal PowerShell:

```powershell
cd frontend

# Instalar dependencias
npm.cmd install

# Iniciar servidor de desarrollo en http://localhost:3000
npm.cmd run dev
```

Abre `http://localhost:3000` en tu navegador. Por defecto se cargará automáticamente el ensayo de ejemplo de enfriamiento y podrás alternar al ensayo de fusión o subir tus propios archivos `.xlsx`.

> **Variable de entorno opcional:** si el backend corre en otra URL o puerto, define `NUXT_PUBLIC_API_BASE` antes de ejecutar Nuxt (por defecto `http://localhost:8000`).

---

## Formato Esperado de los Archivos Excel (`.xlsx`)

El cargador basado en **Polars** detecta automáticamente las columnas y permite reasignarlas manualmente desde la interfaz. Se recomienda incluir tres columnas:

| Columna sugerida | Tipo / Unidad | Descripción |
| :--- | :--- | :--- |
| `tiempo_s` (o `timestamp`, `ms`, `tiempo_min`) | Numérico o fecha/hora | Marca temporal de la ESP32 (convertida automáticamente a segundos desde `t = 0`). |
| `pt100_sustancia_c` (o `temp_sustancia`, `t1`) | Numérico (°C) | Lectura del RTD Pt100 inmerso en la sustancia. |
| `pt100_bano_maria_c` (o `temp_bano`, `t2`) | Numérico (°C) | Lectura del RTD Pt100 inmerso en el baño María. |

Las lecturas corruptas o fuera del rango físico válido del Pt100 (`[-200, 850] °C`, `NaN` o desconexiones del MAX31865) se filtran automáticamente durante la limpieza.

---

## Endpoints Principales de la API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Estado del servicio y versiones activas de Python y Polars. |
| `GET` | `/api/samples` | Catálogo de archivos `.xlsx` de ejemplo disponibles. |
| `POST` | `/api/excel/inspect` | Inspecciona un `.xlsx`: devuelve hojas, columnas, unidad de tiempo y mapeo sugerido. |
| `POST` | `/api/excel/analyze` | Ejecuta el pipeline completo (Polars + SciPy) y devuelve series, *plateau*, *liquidus*, *solidus*, sobreenfriamiento, ΔT, fracción de fase y evaluación de calibración. |
| `POST` | `/api/excel/export-csv` | Exporta los datos procesados y etiquetados (`in_plateau`, `delta_t`, `dt_dt_c_per_min`, `phase_fraction`) en formato CSV. |

---

## Verificación y Pruebas

### Pruebas automatizadas del backend (`pytest`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Verificación de tipos y compilación de producción del frontend (`Nuxt 4`)
```powershell
cd frontend
.\node_modules\.bin\nuxi.cmd typecheck
npm.cmd run build
```

### Ejecución del backend con Docker
```powershell
cd backend
docker build -t analisis-temperatura-api .
docker run -p 8000:8000 analisis-temperatura-api
```
