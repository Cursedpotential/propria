// The Analysis copy of one Intake conversation, matched by the page's Intake pins and the
// conversation key. Until analysis/main holds the selected copy, the viewer's Analysis
// store answers "not in Analysis yet" and this panel says so.
// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).
import { useEffect, useState } from 'react'
import axios from 'axios'
import { intakeError } from '../intake'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8085/api'

function AnalysisCopy({ conversation }) {
  const [state, setState] = useState({ loading: true })

  useEffect(() => {
    let current = true
    setState({ loading: true })
    axios.get(`${API_BASE}/analysis/thread`, { params: { address: conversation.address } })
      .then((response) => { if (current) setState({ loading: false, data: response.data }) })
      .catch((error) => { if (current) setState({ loading: false, error: intakeError(error) }) })
    return () => { current = false }
  }, [conversation.address])

  if (state.loading) return <p className="text-muted" role="status">Reading the Analysis copy…</p>
  if (state.error) return <div className="alert alert-danger" role="alert">{state.error}</div>
  if (state.data.state === 'not_in_analysis') {
    return (
      <div className="alert alert-secondary" role="status">
        <div className="fw-semibold">Not in Analysis yet</div>
        <div className="small">{state.data.reason}</div>
        <div className="small mt-1">Conversation key <code>{conversation.address}</code>. Tick it and Send to Analysis to select the whole conversation.</div>
      </div>
    )
  }
  return <pre className="small">{JSON.stringify(state.data, null, 2)}</pre>
}

export default AnalysisCopy
