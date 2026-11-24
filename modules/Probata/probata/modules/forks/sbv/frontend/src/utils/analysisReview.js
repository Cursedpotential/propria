// The Workbench tab keeps the owner's authentication and makes the authorized request.
const launch = new URLSearchParams(window.location.hash.slice(1))
const nonce = launch.get('review_nonce')
const workbenchOrigin = launch.get('review_origin')
const trustedWorkbench = import.meta.env.VITE_PROPRIA_WORKBENCH_ORIGIN || 'https://workbench.tilapia-skilift.ts.net'
let workbench = null
const connection = nonce && workbenchOrigin === trustedWorkbench ? new Promise(resolve => {
  function connect(event) {
    if (event.origin !== workbenchOrigin || event.data?.nonce !== nonce || event.data.type !== 'propria.sbv.review') return
    workbench = event.source
    window.removeEventListener('message', connect)
    resolve()
  }
  window.addEventListener('message', connect)
}) : null

export function reviewRequestId() {
  return [...crypto.getRandomValues(new Uint8Array(16))].map(value => value.toString(16).padStart(2, '0')).join('')
}

export function analysisOriginalUrl(path) {
  if (!workbench || typeof path !== 'string' || !path.startsWith('/api/context-reader/records/')) return null
  return new URL(path, workbenchOrigin).href
}

export async function requestSelectionReview(payload, requestId, type = 'propria.sbv.select') {
  if (connection && !workbench) {
    let timer
    try {
      await Promise.race([connection, new Promise(resolve => { timer = window.setTimeout(resolve, 4000) })])
    } finally {
      window.clearTimeout(timer)
    }
  }
  if (!workbench) {
    return Promise.reject(new Error('Open this generation from its processing run in Workbench to send a selection.'))
  }
  return new Promise((resolve, reject) => {
    function receive(event) {
      if (event.source !== workbench || event.origin !== workbenchOrigin ||
        event.data?.nonce !== nonce || event.data.type !== 'propria.sbv.selection-reply' ||
        event.data.requestId !== requestId) return
      window.clearTimeout(timer)
      window.removeEventListener('message', receive)
      if (event.data.ok) resolve(event.data.result)
      else reject(new Error(event.data.error))
    }
    const timer = window.setTimeout(() => {
      window.removeEventListener('message', receive)
      reject(new Error('Workbench did not answer. Keep the same selection to retry.'))
    }, 40_000)
    window.addEventListener('message', receive)
    workbench.postMessage({ ...payload, type, requestId, nonce }, workbenchOrigin)
  })
}
