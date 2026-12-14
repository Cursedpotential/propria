/*
 * Copyright 2021 Google Inc. All rights reserved.
 * Licensed under the Apache License, Version 2.0.
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Shared Explore logic extracted from BarChart.vue and Explore.vue.
 */

export type HistogramData = Record<string, number>;

export function histogramOptions() {
  return {
    chart: {
      type: "bar" as const,
      zoom: { enabled: false, type: "x" as const, autoScaleYaxis: true },
      foreColor: "#fff",
      animations: { enabled: true, speed: 50, animateGradually: { enabled: true, delay: 50 } },
      toolbar: { show: true, tools: { download: false, selection: true, zoom: true, zoomin: true, zoomout: true } },
    },
    tooltip: { enabled: true, followCursor: false, theme: "dark" as const },
    plotOptions: { bar: { columnWidth: "95%", borderRadius: 4 } },
    dataLabels: { enabled: false },
    grid: { xaxis: { lines: { show: false } }, yaxis: { lines: { show: false } } },
    xaxis: { type: "datetime" as const, tickPlacement: "on" as const },
  };
}

export function histogramSeries(data: HistogramData): Array<[number, number]> {
  return Object.entries(data).map(([key, count]) => [Number.parseInt(key, 10), count]);
}

export function histogramRangeChip(start: string, end: string) {
  return { field: "", type: "datetime_range", value: start + "," + end, operator: "must", active: true } as const;
}

export function replaceHistogramRange<T extends { type: string }>(chips: readonly T[], chip: T): T[] {
  return [...chips.filter((item) => item.type !== "datetime_range"), chip];
}
