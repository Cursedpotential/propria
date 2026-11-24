// Read the selected conversation using the same Intake pins as the source view.
import { useEffect, useState } from 'react'
import { analysisOriginalUrl, requestSelectionReview, reviewRequestId } from '../utils/analysisReview'

function AnalysisCopy({ conversation, matterId }) {
  const [state, setState] = useState({ loading: true })

  useEffect(() => {
    let current = true
    setState({ loading: true })
    if (matterId) {
      requestSelectionReview({ matter_id: matterId, conversation_key: conversation.address },
        reviewRequestId(), 'propria.sbv.analysis-thread')
        .then(data => { if (current) setState({ loading: false, data }) })
        .catch(error => { if (current) setState({ loading: false, error: error.message }) })
    }
    return () => { current = false }
  }, [conversation.address, matterId])

  if (state.loading) return <p className="text-muted" role="status">Reading the Analysis copy…</p>
  if (state.error) return <div className="alert alert-danger" role="alert">{state.error}</div>
  if (state.data.state === 'not_in_analysis') {
    return (
      <div className="alert alert-secondary" role="status">
        <div className="fw-semibold">Not in Analysis yet</div>
        <div className="small">Select the conversation and choose Send to Analysis to publish its raw records.</div>
      </div>
    )
  }
  if (state.data.state === 'selected') return <p role="status">Selected. The raw records are awaiting publication.</p>
  return <div className="px-3">
    {state.data.truncated && <p className="text-muted">Showing the first available page of raw records.</p>}
    <ol className="list-unstyled">
      {state.data.records.map(record => {
        const originalUrl = analysisOriginalUrl(record.original_url)
        return (
          <li className="border-bottom py-2" key={record.ordinal}>
            <div className="small text-muted">{record.kind.toUpperCase()} · {record.address} · {record.source_pos}</div>
            <div style={{ whiteSpace: 'pre-wrap' }}>{record.text || (record.kind === 'mms' ? 'MMS without a text part' : '')}</div>
            {originalUrl && <a href={originalUrl} target="_blank" rel="noreferrer">Open exact source record</a>}
          </li>
        )
      })}
    </ol>
  </div>
}

export default AnalysisCopy
