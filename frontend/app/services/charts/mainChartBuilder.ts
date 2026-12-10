import type { EChartsOption } from 'echarts'
import { getChartThemePalette } from '~/services/charts/chartTheme'
import { buildGapAwarePoints, buildGapMarkAreas } from '~/services/charts/gapSeriesHelper'
import type { MainChartOptionBuilder, MainChartRenderConfig } from '~/types/contracts'
import type { ThermalAnalysisResponse } from '~/types/thermal'

/**
 * SRP: construye únicamente la configuración ECharts de la curva principal
 * (Pt100 Sustancia vs. Pt100 Baño María + marcas de plateau, liquidus, solidus, sobreenfriamiento y huecos).
 */
export class DualPt100MainChartBuilder implements MainChartOptionBuilder {
  buildOption(result: ThermalAnalysisResponse, config: MainChartRenderConfig): EChartsOption {
    const { series, plateau, liquidus, solidus, supercooling, calibration, summary, data_quality } =
      result
    const palette = getChartThemePalette(config.theme)
    const gapThresh = summary.gap_threshold_s

    const subSmooth = buildGapAwarePoints(
      series,
      (p) => p.temp_substance_smooth,
      gapThresh,
      config.breakOnGaps
    )
    const bathSmooth = buildGapAwarePoints(
      series,
      (p) => p.temp_bath_smooth,
      gapThresh,
      config.breakOnGaps
    )
    const subRaw = buildGapAwarePoints(
      series,
      (p) => p.temp_substance,
      gapThresh,
      config.breakOnGaps
    )
    const bathRaw = buildGapAwarePoints(
      series,
      (p) => p.temp_bath,
      gapThresh,
      config.breakOnGaps
    )

    const markAreaData: any[] = [
      ...buildGapMarkAreas(data_quality.time_gaps, config.breakOnGaps, palette),
    ]

    if (plateau.detected && plateau.start_time_s !== null && plateau.end_time_s !== null) {
      markAreaData.push([
        {
          name: `Plateau (${plateau.duration_s?.toFixed(0)} s)`,
          xAxis: plateau.start_time_s,
          itemStyle: {
            color: palette.plateauFill,
            borderColor: palette.plateauBorder,
            borderWidth: 1,
            borderType: 'dashed',
          },
          label: {
            color: palette.plateauLabel,
            fontWeight: 700,
            fontSize: 11,
            position: 'insideTop',
            distance: 8,
          },
        },
        { xAxis: plateau.end_time_s },
      ])
    }

    const markPoints: any[] = []
    const markLines: any[] = []

    if (liquidus) {
      markPoints.push({
        name: 'Liquidus',
        coord: [liquidus.time_s, liquidus.temperature_c],
        value: `T_L ${liquidus.temperature_c.toFixed(2)} °C`,
        symbol: 'pin',
        symbolSize: 44,
        itemStyle: { color: palette.liquidusColor },
        label: { fontSize: 10, fontWeight: 700, color: '#fff' },
      })
      markLines.push({
        name: 'Liquidus',
        yAxis: liquidus.temperature_c,
        lineStyle: { color: palette.liquidusColor, type: 'dashed', width: 1.4 },
        label: {
          formatter: `Liquidus: ${liquidus.temperature_c.toFixed(2)} °C`,
          color: palette.liquidusLabel,
          fontWeight: 600,
          position: 'insideEndTop',
        },
      })
    }

    if (solidus) {
      markPoints.push({
        name: 'Solidus',
        coord: [solidus.time_s, solidus.temperature_c],
        value: `T_S ${solidus.temperature_c.toFixed(2)} °C`,
        symbol: 'diamond',
        symbolSize: 14,
        itemStyle: { color: palette.solidusColor, borderColor: palette.background, borderWidth: 1.5 },
        label: {
          show: true,
          position: 'bottom',
          formatter: `Solidus: ${solidus.temperature_c.toFixed(2)} °C`,
          color: palette.solidusLabel,
          fontWeight: 700,
          fontSize: 11,
          backgroundColor: palette.labelPillBg,
          padding: [2, 5],
          borderRadius: 4,
        },
      })
    }

    if (supercooling.detected && supercooling.min_point) {
      markPoints.push({
        name: 'Sobreenfriamiento',
        coord: [supercooling.min_point.time_s, supercooling.min_point.temperature_c],
        value: 'T_mín',
        symbol: 'circle',
        symbolSize: 11,
        itemStyle: {
          color: palette.supercoolColor,
          borderColor: palette.background,
          borderWidth: 1.5,
        },
        label: {
          show: true,
          position: 'bottom',
          formatter: `Sobreenfriamiento: ${supercooling.min_point.temperature_c.toFixed(2)} °C`,
          color: palette.supercoolLabel,
          fontWeight: 700,
          fontSize: 11,
          backgroundColor: palette.labelPillBg,
          padding: [2, 5],
          borderRadius: 4,
        },
      })
    }

    if (calibration) {
      markLines.push({
        name: 'T_ref',
        yAxis: calibration.reference_temp_c,
        lineStyle: { color: palette.refLineColor, type: 'dotted', width: 1.5 },
        label: {
          formatter: `T_ref: ${calibration.reference_temp_c.toFixed(2)} °C`,
          color: palette.refLineColor,
          position: 'insideStartTop',
        },
      })
    }

    if (config.pickStartTimeS !== null && config.pickStartTimeS !== undefined) {
      markLines.push({
        name: 'Inicio selección',
        xAxis: config.pickStartTimeS,
        lineStyle: { color: '#f59e0b', type: 'dashed', width: 2.2 },
        label: {
          formatter: `Clic 1: ${config.pickStartTimeS.toFixed(1)} s`,
          color: '#d97706',
          fontWeight: 700,
          backgroundColor: palette.labelPillBg,
          padding: [2, 6],
          borderRadius: 4,
          position: 'insideEndTop',
        },
      })
    }

    const chartSeries: any[] = [
      {
        name: 'Pt100 Sustancia (suavizada)',
        type: 'line',
        data: subSmooth,
        connectNulls: !config.breakOnGaps,
        showSymbol: false,
        smooth: false,
        lineStyle: { color: palette.substanceColor, width: 2.6 },
        itemStyle: { color: palette.substanceColor },
        z: 5,
        markArea: markAreaData.length ? { silent: true, data: markAreaData } : undefined,
        markPoint: markPoints.length ? { data: markPoints } : undefined,
        markLine: markLines.length ? { silent: true, symbol: 'none', data: markLines } : undefined,
      },
      {
        name: 'Pt100 Baño María (suavizada)',
        type: 'line',
        data: bathSmooth,
        connectNulls: !config.breakOnGaps,
        showSymbol: false,
        smooth: false,
        lineStyle: { color: palette.bathColor, width: 2.2, type: 'solid' },
        itemStyle: { color: palette.bathColor },
        z: 4,
      },
    ]

    if (config.showRaw) {
      chartSeries.push(
        {
          name: 'Pt100 Sustancia (cruda)',
          type: 'line',
          data: subRaw,
          connectNulls: !config.breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.substanceRawColor, width: 1 },
          itemStyle: { color: palette.substanceRawColor },
          z: 2,
        },
        {
          name: 'Pt100 Baño María (cruda)',
          type: 'line',
          data: bathRaw,
          connectNulls: !config.breakOnGaps,
          showSymbol: false,
          lineStyle: { color: palette.bathRawColor, width: 1 },
          itemStyle: { color: palette.bathRawColor },
          z: 1,
        }
      )
    }

    return {
      backgroundColor: palette.background,
      animationDuration: 300,
      grid: { top: 46, right: 28, bottom: 72, left: 62 },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: palette.pointerLine } },
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        textStyle: { color: palette.tooltipText, fontSize: 12 },
        formatter: (params: any) => {
          if (!Array.isArray(params) || !params.length) return ''
          const tVal = params[0].axisValue
          const lines = [
            `<div style="font-weight:700;margin-bottom:4px">Tiempo: ${Number(tVal).toFixed(1)} s</div>`,
          ]
          for (const p of params) {
            const y = Array.isArray(p.value) ? p.value[1] : p.value
            if (y === null || y === undefined) continue
            lines.push(
              `<div>${p.marker} ${p.seriesName}: <strong>${Number(y).toFixed(3)} °C</strong></div>`
            )
          }
          return lines.join('')
        },
      },
      legend: {
        top: 6,
        left: 0,
        textStyle: { color: palette.legendText, fontSize: 12 },
      },
      toolbox: {
        right: 12,
        top: 0,
        iconStyle: { borderColor: palette.toolboxIcon },
        feature: {
          dataZoom: { yAxisIndex: 'none', title: { zoom: 'Zoom área', back: 'Restaurar zoom' } },
          restore: { title: 'Restaurar' },
          saveAsImage: {
            title: 'Guardar PNG',
            name: `curva_termica_${result.summary.mode}`,
            pixelRatio: 2,
          },
        },
      },
      xAxis: {
        type: 'value',
        name: 'Tiempo (s)',
        nameLocation: 'middle',
        nameGap: 28,
        nameTextStyle: { color: palette.axisName },
        min: 'dataMin',
        max: 'dataMax',
        axisLine: { lineStyle: { color: palette.axisLine } },
        axisLabel: { color: palette.axisLabel },
        splitLine: { lineStyle: { color: palette.splitLineMinor } },
      },
      yAxis: {
        type: 'value',
        name: 'Temperatura (°C)',
        nameTextStyle: { color: palette.axisName },
        scale: true,
        axisLine: { lineStyle: { color: palette.axisLine } },
        axisLabel: { color: palette.axisLabel, formatter: '{value} °C' },
        splitLine: { lineStyle: { color: palette.splitLineMajor, type: 'dashed' } },
      },
      dataZoom: [
        {
          type: 'inside',
          xAxisIndex: 0,
          disabled: Boolean(config.isPicking),
        },
        {
          type: 'slider',
          xAxisIndex: 0,
          height: 22,
          bottom: 10,
          backgroundColor: palette.zoomBg,
          borderColor: palette.zoomBorder,
          fillerColor: palette.zoomFiller,
          textStyle: { color: palette.zoomText },
        },
      ],
      series: chartSeries,
    }
  }
}

export const defaultMainChartBuilder: MainChartOptionBuilder = new DualPt100MainChartBuilder()
