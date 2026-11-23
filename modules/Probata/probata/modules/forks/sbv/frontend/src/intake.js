// Intake source for the viewer: the URL's four pins (unit_id, occurrence_id, version_id,
// generation_id) open the records package processing stored in Intake instead of this
// viewer's own SQLite imports. The pins are read from the page URL only, all four or none,
// and are kept on every in-app link so a reload opens the same generation.
// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).

export const PIN_PARAMS = ['unit_id', 'occurrence_id', 'version_id', 'generation_id']

// API paths that have an Intake source; every other path is called without pins.
const INTAKE_PATHS = ['/conversations', '/messages', '/media', '/media-items', '/daterange', '/intake/', '/analysis/']

/** Read the pins from a query string. Output: { pins, error }; pins is null without any pin. */
export function readIntakePins(search) {
  const params = new URLSearchParams(search)
  if (!PIN_PARAMS.some((name) => params.has(name))) return { pins: null, error: null }
  const pins = {}
  for (const name of PIN_PARAMS) {
    const value = params.get(name)
    if (!value || !value.trim()) {
      return { pins: null, error: 'This link names only some Intake pins. It needs unit_id, occurrence_id, version_id and generation_id.' }
    }
    pins[name] = value
  }
  return { pins, error: null }
}

const initial = readIntakePins(typeof window === 'undefined' ? '' : window.location.search)
const reviewHash = typeof window !== 'undefined' && new URLSearchParams(window.location.hash.slice(1)).has('review_nonce')
  ? window.location.hash : ''

/** The pins this page was opened with, or null for the SQLite imports. */
export const intakePins = initial.pins
/** Why the page's pins were refused, or null. */
export const intakePinsError = initial.error

/** The query string that keeps the pins on an in-app link ('' without pins). */
export function intakeSearch() {
  if (!intakePins) return ''
  return '?' + new URLSearchParams(intakePins).toString() + reviewHash
}

/** Add the pins to every Intake-capable API request made with this axios instance. */
export function installIntakePins(axios, apiBase) {
  if (!intakePins) return
  axios.interceptors.request.use((config) => {
    const url = config.url || ''
    if (url.startsWith(apiBase)) {
      const path = url.slice(apiBase.length)
      if (INTAKE_PATHS.some((prefix) => path === prefix || path.startsWith(prefix.endsWith('/') ? prefix : prefix + '?'))) {
        config.params = { ...(config.params || {}), ...intakePins }
      }
    }
    return config
  })
}

/** The message text an Intake API error carries, for display. */
export function intakeError(error) {
  return error?.response?.data?.error || error?.message || 'The Intake source did not answer.'
}

/** The pins as extra query parameters for a URL built by hand, such as an <img> src ('' without pins). */
export function intakeQuery() {
  if (!intakePins) return ''
  return '&' + new URLSearchParams(intakePins).toString()
}
