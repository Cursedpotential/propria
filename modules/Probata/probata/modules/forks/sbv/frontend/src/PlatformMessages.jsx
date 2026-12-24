import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import axios from 'axios'
import ConversationList from './components/ConversationList'
import MessageThread from './components/MessageThread'
import '../../../../workbench/web/src/app/unit-workspace/workspace-tokens.css'
import './PlatformMessages.css'

const tablesUrl = '/v1/sms/tables'

function contactLabel(value) {
  const names = [value].flat(Infinity)
  const label = names.find(name =>
    typeof name === 'string' && !['', 'null', 'unknown', '(unknown)'].includes(name.trim().toLowerCase())
  )
  return label?.trim() || null
}

function PaneDivider({ pane, label }) {
  const ref = useRef(null)
  const key = 'messages.width.' + pane

  function resize(width, save) {
    const divider = ref.current
    const grid = divider.parentElement
    const available = grid.clientWidth - divider.previousElementSibling.offsetLeft
    const value = Math.round(Math.min(Math.max(120, width), Math.max(120, available - 320)))
    grid.style.setProperty('--' + pane, value + 'px')
    divider.setAttribute('aria-valuenow', String(value))
    divider.setAttribute('aria-valuemax', String(Math.max(120, available - 320)))
    if (save) localStorage.setItem(key, String(value))
  }

  useLayoutEffect(() => {
    const divider = ref.current
    const apply = () => {
      if (divider.offsetWidth) resize(Number(localStorage.getItem(key)) || divider.previousElementSibling.offsetWidth, false)
    }
    apply()
    window.addEventListener('resize', apply)
    return () => window.removeEventListener('resize', apply)
  }, [key])

  function move(event, save) {
    const el = ref.current
    if (!el.hasPointerCapture(event.pointerId)) return
    resize(event.clientX - el.previousElementSibling.getBoundingClientRect().left, save)
  }

  return <div ref={ref} role="separator" aria-label={label} aria-orientation="vertical"
    aria-valuemin={120} tabIndex={0} className="platform-messages__divider"
    onPointerDown={event => {
      event.preventDefault()
      event.currentTarget.setPointerCapture(event.pointerId)
    }}
    onPointerMove={event => move(event, false)}
    onPointerUp={event => move(event, true)}
    onKeyDown={event => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
      event.preventDefault()
      resize(ref.current.previousElementSibling.offsetWidth + (event.key === 'ArrowRight' ? 16 : -16), true)
    }} />
}

export default function PlatformMessages() {
  const [tables, setTables] = useState([])
  const [tableId, setTableId] = useState('')
  const [tablesError, setTablesError] = useState(false)
  const [tablesLoaded, setTablesLoaded] = useState(false)
  const table = tables.find(item => item.id === tableId)
  useEffect(() => {
    const controller = new AbortController()
    const refresh = () => axios.get(tablesUrl, { signal: controller.signal }).then(({ data }) => {
      setTablesError(false)
      setTables(data.items)
      setTablesLoaded(true)
      const requested = new URLSearchParams(window.location.search).get('table')
      const defaultTable = data.items.find(item => item.kind === 'normalized') ?? data.items[0]
      setTableId(data.items.some(item => item.id === requested) ? requested : (defaultTable?.id ?? ''))
    }).catch(error => {
      if (!axios.isCancel(error)) setTablesError(true)
    })
    refresh()
    window.addEventListener('focus', refresh)
    return () => {
      controller.abort()
      window.removeEventListener('focus', refresh)
    }
  }, [])

  function chooseTable(id) {
    setTableId(id)
    const url = new URL(window.location.href)
    url.searchParams.set('table', id)
    window.history.replaceState(window.history.state, '', url)
  }

  const selector = (
      <label className="platform-messages__table-select">
        <span className="visually-hidden">Message table</span>
        <select value={tableId} disabled={!tables.length} onChange={event => chooseTable(event.target.value)}>
          {!tables.length && <option value="">{tablesError ? 'Tables unavailable' : tablesLoaded ? 'No tables' : 'Loading tables…'}</option>}
          {[['normalized', 'Normalized'], ['raw', 'Raw']].map(([kind, label]) => {
            const group = tables.filter(item => item.kind === kind)
            return group.length > 0 && (
              <optgroup key={kind} label={label}>
                {group.map(item => <option key={item.id} value={item.id}>{item.kind === 'normalized' ? 'Timeline' : item.label}</option>)}
              </optgroup>
            )
          })}
        </select>
      </label>
  )
  const timeline = table?.kind === 'normalized'
  return (
    <main className="propria-workspace-v1 platform-messages" data-timeline={timeline}>
      {tablesError && <p role="alert">Couldn’t refresh the table list.</p>}
      {!table && selector}
      {timeline && <section aria-label="Normalized message timeline" className="platform-messages__reader platform-messages__timeline">
        <MessageThread key={table.id} messageTableId={table.id} timelineTotal={table.total} tableSelector={selector}
          timelineUrl={tablesUrl + '/' + encodeURIComponent(table.id) + '/window'} />
      </section>}
      {table?.kind === 'raw' && <TableMessages key={table.id} table={table} selector={selector} />}
      <ImportStatus />
    </main>
  )
}

function ImportStatus() {
  const [jobs, setJobs] = useState([])
  const [state, setState] = useState('Connecting')
  useEffect(() => {
    let socket, timer
    function connect() {
      if (document.hidden || socket) return
      const url = new URL('/v1/activity/messages/live', location.href)
      url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      socket = new WebSocket(url)
      socket.onmessage = event => {
        setJobs(JSON.parse(event.data).items)
        setState('Live')
      }
      socket.onclose = () => {
        setState('Reconnecting')
        socket = null
        timer = setTimeout(connect, 5000)
      }
    }
    function disconnect() {
      clearTimeout(timer)
      if (socket) {
        socket.onclose = null
        socket.close()
        socket = null
      }
    }
    const change = () => document.hidden ? disconnect() : connect()
    change()
    document.addEventListener('visibilitychange', change)
    return () => { disconnect(); document.removeEventListener('visibilitychange', change) }
  }, [])
  const running = jobs.filter(j => j.status === 'running')
  const failures = jobs.filter(j => !['running', 'completed'].includes(j.status))
  const current = running[0] || jobs[0]
  function receipt(job) {
    const n = job.result?.native
    return n ? `${n.added} added to RAW · ${n.already_present} duplicates · ${n.normalized} normalized`
      : job.failure || job.pending_activities?.[0]?.activity_type || job.status
  }
  const title = job => job.result?.package || job.task?.format?.replaceAll('_', ' ') || 'Message import'
  return <details className="import-log">
    <summary>
      <strong>Imports</strong>
      <span role="status" data-state={current?.status}>{state !== 'Live' ? state : running.length
        ? `${running.length} running` : current?.status || 'Idle'}</span>
      {current && <span className="import-current">{title(current)} · {receipt(current)}</span>}
      {failures.length > 0 && <b data-state="failed">{failures.length} failed</b>}
      <span>Receipts</span>
    </summary>
    <section aria-label="Recent import receipts">
      {jobs.map(job => <article key={job.run_id}>
        <span data-state={job.status}>{job.status}</span>
        <strong>{title(job)}</strong>
        <span>{receipt(job)}</span>
        <time dateTime={job.started_at}>{new Date(job.started_at).toLocaleString()}
          {job.closed_at && ` · ${Math.round((Date.parse(job.closed_at) - Date.parse(job.started_at)) / 1000)}s`}</time>
      </article>)}
      {!jobs.length && <p>No recent import receipts loaded.</p>}
    </section>
  </details>
}

function TableMessages({ table, selector }) {
  const [conversations, setConversations] = useState([])
  const [conversation, setConversation] = useState(null)
  const [showThread, setShowThread] = useState(false)
  const list = useRef(null)
  const listTop = useRef(0)
  const opener = useRef(null)
  const backButton = useRef(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const endpoint = tablesUrl + '/' + encodeURIComponent(table.id)

  useEffect(() => {
    const controller = new AbortController()
    axios.get(endpoint + '/conversations', { signal: controller.signal }).then(({ data }) => {
      const rows = data.items.map(item => ({ ...item, contact_name: contactLabel(item.contact_name) }))
      setConversations(rows)
      if (rows.length) {
        setConversation(rows[0])
        setShowThread(true)
      }
      setLoading(false)
    }).catch(error => {
      if (axios.isCancel(error)) return
      setError(true)
      setLoading(false)
    })
    return () => controller.abort()
  }, [endpoint])

  useLayoutEffect(() => {
    if (!window.matchMedia('(max-width: 760px)').matches) return
    if (showThread) {
      backButton.current?.focus({ preventScroll: true })
    } else if (list.current) {
      list.current.scrollTop = listTop.current
      const target = opener.current?.isConnected ? opener.current : list.current
      target.focus({ preventScroll: true })
    }
  }, [showThread])

  function openConversation(next, event) {
    listTop.current = list.current.scrollTop
    opener.current = event?.currentTarget
    setConversation(next)
    setShowThread(true)
  }

  return (
    <>
      <section ref={list} aria-label="Conversations" tabIndex={-1} data-show-thread={showThread}
        className="platform-messages__conversations">
        {selector}
        {error ? <p role="alert" className="p-3">Couldn’t load conversations from {table.label}.</p>
          : !loading && !conversations.length ? <p className="p-3">This table has no conversations.</p>
            : <ConversationList conversations={conversations} selectedConversation={conversation}
                onSelectConversation={openConversation} loading={loading} />}
      </section>
      <PaneDivider pane="threads-width" label="Conversation list width" />
      <section aria-label="Message thread" data-show-thread={showThread} className="platform-messages__reader">
        <button ref={backButton} type="button" className="btn btn-outline-secondary btn-sm platform-messages__back"
          onClick={() => setShowThread(false)}>Back to conversations</button>
        <MessageThread key={conversation ? `${conversation.type}:${conversation.address}` : undefined} conversation={conversation}
          messageTableId={table.id} messagesUrl={endpoint + '/messages'} />
      </section>
    </>
  )
}
