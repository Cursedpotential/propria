import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import axios from 'axios'
import ConversationList from './components/ConversationList'
import MessageThread from './components/MessageThread'
import datasetTable from '../../../../workbench/web/src/donors/dremio/icons/entities__dataset-table.svg'
import datasetView from '../../../../workbench/web/src/donors/dremio/icons/entities__dataset-view.svg'
import '../../../../workbench/web/src/donors/dremio/dremio.css'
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
  const container = new URLSearchParams(window.location.search).get('container')
  const returnHref = container && /^ctr_[0-9a-f]+$/.test(container)
    ? '/workspace?container=' + encodeURIComponent(container)
    : '/workspace'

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

  return (
    <main className="platform-messages">
      <header className="platform-messages__header">
        <h1>Messages</h1>
        <nav aria-label="Workbench">
          <a href="/sms">Import a backup</a>
          <a href={returnHref}>Workbench</a>
        </nav>
      </header>
      <label className="platform-messages__table-select">
        <span>Message table</span>
        <select value={tableId} disabled={!tables.length} onChange={event => chooseTable(event.target.value)}>
          {!tables.length && <option value="">{tablesError ? 'Tables unavailable' : tablesLoaded ? 'No tables' : 'Loading tables…'}</option>}
          {[['normalized', 'Normalized'], ['raw', 'Raw']].map(([kind, label]) => {
            const group = tables.filter(item => item.kind === kind)
            return group.length > 0 && (
              <optgroup key={kind} label={label}>
                {group.map(item => <option key={item.id} value={item.id}>{item.label}{Number.isFinite(item.total) ? ` · ${item.total.toLocaleString()}` : ""}</option>)}
              </optgroup>
            )
          })}
        </select>
      </label>
      <aside className="dremio-ui platform-messages__datasets" aria-label="Message tables">
        <h2 className="visually-hidden">Message tables</h2>
        {tablesError && <p role="alert">Couldn’t load message tables. Reload the page to retry.</p>}
        {!tablesError && !tables.length && <p role="status">{tablesLoaded ? 'No message tables.' : 'Loading message tables…'}</p>}
        {[['normalized', 'Normalized'], ['raw', 'Raw']].map(([kind, label]) => {
          const group = tables.filter(item => item.kind === kind)
          return group.length > 0 && (
            <section className="platform-messages__table-group" key={kind} aria-label={label}>
              <h3>{label}</h3>
              {group.map(item => (
                <button key={item.id} type="button" onClick={() => chooseTable(item.id)}
                  aria-pressed={item.id === tableId} className="datasetItemLabel-item">
                  <img src={kind === 'raw' ? datasetTable : datasetView} width="18" height="18" alt="" />
                  <span className="datasetItemLabel-item__content">
                    <span className="datasetItemLabel-name">{item.kind === "normalized" ? "Timeline" : item.label}</span>
                    <span className="datasetItemLabel-path" title={item.id}>{Number.isFinite(item.total) ? `${item.total.toLocaleString()} messages` : item.id}</span>
                  </span>
                </button>
              ))}
            </section>
          )
        })}
      </aside>
      <PaneDivider pane="tables-width" label="Table list width" />
      {table?.kind === 'normalized' && (
        <section aria-label="Normalized message timeline" className="platform-messages__reader platform-messages__timeline">
          <MessageThread key={table.id} timelineTotal={table.total}
            timelineUrl={tablesUrl + '/' + encodeURIComponent(table.id) + '/window'}
            />
        </section>
      )}
      {table?.kind === 'raw' && <TableMessages key={table.id} table={table} />}
    </main>
  )
}

function TableMessages({ table }) {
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
        <h2>Conversations</h2>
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
          messagesUrl={endpoint + '/messages'} />
      </section>
    </>
  )
}
