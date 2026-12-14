<!--
Copyright 2021 Google Inc. All rights reserved.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
-->
<template>
  <div>
    <apexchart height="250" type="bar" :options="options" :series="series"></apexchart>
  </div>
</template>

<script>
import Apexchart from 'vue3-apexcharts'
import EventBus from "@/event-bus.js";
import { histogramOptions, histogramRangeChip, histogramSeries } from './explore-histogram'


export default {
  props: ['chartData'],
  components: { Apexchart },
  data: function () {
    const options = histogramOptions()
    return {
      options: {
        ...options,
        chart: {
          ...options.chart,
          animations: {
            ...options.chart.animations,
            easing: 'easeinout',
            dynamicAnimation: {
              enabled: true,
              speed: 50,
            },
          },
          colors: ['#4285f'],
          events: {
            dataPointSelection: (event, chartContext, config) => {
              this.emitFilterRequest(config)
            },
          },
        },
        tooltip: {
          ...options.tooltip,
          x: {
            formatter: (timestamp) => {
              let timerange = this.getBucketDateTimeRange(timestamp)
              let duration = this.$moment.duration(timerange.start.diff(timerange.end))
              return `${timerange.start.format('YYYY-MM-DD HH:mm:ss')} + ${duration.humanize()}`
            },
          },
        },
      },
    }
  },
  computed: {
    series() {
      let series = {
        name: 'Events',
        data: [],
      }
      if (this.chartData) {
        series.data = histogramSeries(this.chartData.data)
        return [series]
      }
      return [series]
    },
  },
  methods: {
    getBucketDateTimeRange(timestamp) {
      let startDatetime = this.$moment.utc(timestamp)

      // Get bucket interval from Elasticsearch. Format: 3M, 1s etc
      let intervalSplit = this.chartData.interval.split(/(\d+)/)
      let intervalCount = intervalSplit[1]
      let intervalPeriod = intervalSplit[2]

      // Calculate the end of bucket time range using the interval
      let endDatetime = this.$moment.utc(timestamp).add(parseInt(intervalCount), intervalPeriod)
      return { start: startDatetime, end: endDatetime }
    },
    emitFilterRequest(config) {
      let dataPointIndex = config.selectedDataPoints[0][0]
      let series = config.w.config.series[0]['data']

      // Exit early if this is the last bucket.
      if (series.length === 1) {
        return
      }

      let timestamp = series[dataPointIndex][0]
      let timerange = this.getBucketDateTimeRange(timestamp)

      let chip = histogramRangeChip(timerange.start.toISOString(), timerange.end.toISOString())
      this.$emit('addChip', chip)
    },
    setTheme() {
      if (localStorage.theme === 'dark') {
        this.options = {
          chart: {
            foreColor: '#fff',
          },
          tooltip: {
            theme: 'dark',
          },
        }
      } else {
        this.options = {
          chart: {
            foreColor: '#333',
          },
          tooltip: {
            theme: 'light',
          },
        }
      }
    },
  },
  created() {
    EventBus.$on('isDarkTheme', this.setTheme)
  },
  mounted() {
    this.setTheme()
  },
}
</script>
