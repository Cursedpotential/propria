// Read the selected conversation using the same Intake pins as the source view.
import { useEffect, useState } from 'react'
import { analysisOriginalUrl, requestSelectionReview, reviewRequestId } from '../utils/analysisReview'

function AnalysisCopy({ conversation, matterId, conversationKeyRule }) {
  const [state, setState] = useState({ loading: true })
  const [paging, setPaging] = useState(false)

  useEffect(() => {
    let current = true
    setState({ loading: true })
    if (matterId) {
      requestSelectionReview({ matter_id: matterId, conversation_key: conversation.address,
        conversation_key_rule: conversationKeyRule },
        reviewRequestId(), 'propria.sbv.analysis-thread')
        .then(data => { if (current) setState({ loading: false, data }) })
        .catch(error => { if (current) setState({ loading: false, error: error.message }) })
    }
    return () => { current = false }
  }, [conversation.address, matterId, conversationKeyRule])

  const loadMore = async () => {
    setPaging(true)
    try {
      const data = await requestSelectionReview({ matter_id: matterId, conversation_key: conversation.address,
        conversation_key_rule: conversationKeyRule, offset: state.data.next_offset,
        page_request_key: state.data.page_request_key },
      reviewRequestId(), 'propria.sbv.analysis-thread')
      setState(previous => data.state === 'stored'
        ? { loading: false, data: { ...data, records: [...previous.data.records, ...data.records] } }
        : { loading: false, data })
    } catch (error) {
      setState(previous => ({ ...previous, pageError: error.message }))
    } finally {
      setPaging(false)
    }
  }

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
    {state.data.total != null && <p className="text-muted">{state.data.total} retained raw records</p>}
    {state.data.truncated && state.data.next_offset == null &&
      <p className="text-muted">Showing the first available page of raw records.</p>}
    <ol className="list-unstyled">
      {state.data.records.map(record => {
        const originalUrl = analysisOriginalUrl(record.original_url)
        return (
          <li className="border-bottom py-2" key={record.original_url || record.ordinal}>
            <div className="small text-muted">{record.kind.toUpperCase()} · {record.address} · {record.source_pos}</div>
            <div style={{ whiteSpace: 'pre-wrap' }}>{record.text || (record.kind === 'mms' ? 'MMS without a text part' : '')}</div>
            {originalUrl && <a href={originalUrl} target="_blank" rel="noreferrer">
              {record.source_path && record.byte_end != null
                ? `${record.source_path} · bytes ${record.byte_start}–${record.byte_end - 1}`
                : 'Open exact source record'}
            </a>}
          </li>
        )
      })}
    </ol>
    {state.pageError && <p role="alert" className="text-danger">{state.pageError}</p>}
    {state.data.next_offset != null && <button type="button" className="btn btn-outline-primary" disabled={paging} onClick={loadMore}>
      {paging ? 'Loading…' : 'Load more records'}
    </button>}
  </div>
}

export default AnalysisCopy
