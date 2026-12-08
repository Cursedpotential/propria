import { useEffect, useState } from 'react'
import axios from 'axios'
import ConversationList from './components/ConversationList'
import MessageThread from './components/MessageThread'
import datasetTable from '../../../../workbench/web/src/donors/dremio/icons/entities__dataset-table.svg'
import datasetView from '../../../../workbench/web/src/donors/dremio/icons/entities__dataset-view.svg'
import '../../../../workbench/web/src/donors/dremio/dremio.css'
import './PlatformMessages.css'

const tablesUrl = '/v1/sms/tables'

export default function PlatformMessages() {
  const [tables, setTables] = useState([])
  const [tableId, setTableId] = useState('')
  const [tablesError, setTablesError] = useState(false)
  const table = tables.find(item => item.id === tableId)

  useEffect(() => {
    const controller = new AbortController()
    axios.get(tablesUrl, { signal: controller.signal }).then(({ data }) => {
      setTables(data.items)
      const requested = new URLSearchParams(window.location.search).get('table')
      setTableId(data.items.some(item => item.id === requested) ? requested : (data.items[0]?.id ?? ''))
    }).catch(error => {
      if (!axios.isCancel(error)) setTablesError(true)
    })
    return () => controller.abort()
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
          <a href="/workspace">Workbench</a>
        </nav>
      </header>
      <aside className="dremio-ui platform-messages__datasets" aria-label="Message tables">
        <h2>Message tables</h2>
        {tablesError && <p role="alert">Couldn’t load message tables. Reload the page to retry.</p>}
        {!tablesError && !tables.length && <p role="status">Loading message tables…</p>}
        {[['raw', 'Raw'], ['normalized', 'Normalized']].map(([kind, label]) => {
          const group = tables.filter(item => item.kind === kind)
          return group.length > 0 && (
            <section className="platform-messages__table-group" key={kind} aria-label={label}>
              <h3>{label}</h3>
              {group.map(item => (
                <button key={item.id} type="button" onClick={() => chooseTable(item.id)}
                  aria-pressed={item.id === tableId} className="datasetItemLabel-item">
                  <img src={kind === 'raw' ? datasetTable : datasetView} width="18" height="18" alt="" />
                  <span className="datasetItemLabel-item__content">
                    <span className="datasetItemLabel-name">{item.label}</span>
                    <span className="datasetItemLabel-path">{item.id}</span>
                  </span>
                </button>
              ))}
            </section>
          )
        })}
      </aside>
      {table && <TableMessages key={table.id} table={table} />}
    </main>
  )
}

function TableMessages({ table }) {
  const [conversations, setConversations] = useState([])
  const [conversation, setConversation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const endpoint = tablesUrl + '/' + encodeURIComponent(table.id)

  useEffect(() => {
    const controller = new AbortController()
    axios.get(endpoint + '/conversations', { signal: controller.signal }).then(({ data }) => {
      setConversations(data.items)
      setLoading(false)
    }).catch(error => {
      if (axios.isCancel(error)) return
      setError(true)
      setLoading(false)
    })
    return () => controller.abort()
  }, [endpoint])

  return (
    <>
      <section aria-label="Conversations" className="platform-messages__conversations">
        <h2>Conversations</h2>
        {error ? <p role="alert" className="p-3">Couldn’t load conversations from {table.label}.</p>
          : !loading && !conversations.length ? <p className="p-3">This table has no conversations.</p>
            : <ConversationList conversations={conversations} selectedConversation={conversation}
                onSelectConversation={setConversation} loading={loading} />}
      </section>
      <section aria-label="Message thread" className="platform-messages__reader">
        <MessageThread key={conversation?.address} conversation={conversation} messageLimit={100}
          messagesUrl={endpoint + '/messages'} />
      </section>
    </>
  )
}
