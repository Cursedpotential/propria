import { useState, useEffect, useLayoutEffect, useRef } from 'react'
import { formatConversationAddress, formatSinglePhoneNumber } from '../utils/phoneNumber'
import { useTheme } from '../contexts/ThemeContext'
import { useLocation } from 'react-router-dom'
import axios from 'axios'
import { format } from 'date-fns'
import LazyMedia from './LazyMedia'
import MediaGrid from './MediaGrid'
import AnalysisCopy from './AnalysisCopy'
import { intakePins } from '../intake'

import { API_BASE } from '../apiBase'
import { recordBelongsToTable, selectedMessageExport, selectedMessagePrintPath } from '../utils/selectedMessageExport'

const easternTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York', year: 'numeric', month: 'short', day: 'numeric',
  hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})
function easternMidnight(date) {
  if (!date) return undefined
  const [year, month, day] = date.split('-').map(Number)
  const utcMidnight = Date.UTC(year, month - 1, day)
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone: easternTime.resolvedOptions().timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(utcMidnight)).map(part => [part.type, part.value]))
  const representedUtc = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second)
  return new Date(utcMidnight + (utcMidnight - representedUtc)).toISOString()
}
const platformNames = {
  sms: 'SMS', imessage: 'iMessage', google_voice: 'Google Voice', messenger: 'Messenger',
}

function MessageSource({ message }) {
  const { platform, kind, device_line: line, device_name: device, counterpart, source } = message
  const label = platform === 'sms' && kind === 'mms' ? 'MMS' : platformNames[platform] ?? platform
  const details = [
    ['Device', device && device !== line ? device : null],
    ['Conversation', counterpart],
    ['File', source?.name],
    ['Location', source?.location],
    ['Version', source?.version],
    ['Archive member', source?.member],
    ['Position', source?.position],
    ['Raw record', source?.record],
  ].filter(([, value]) => value != null && value !== '')

  return (
    <div className="small message-source-details">
      <span>{[label, line || device || counterpart].filter(Boolean).join(' · ')}</span>
      {details.length > 0 && (
        <details>
          <summary className="sbv-message-action">Source</summary>
          <dl className="mb-1">
            {details.map(([name, value]) => (
              <div key={name}><dt>{name}</dt><dd className="mb-1">{String(value)}</dd></div>
            ))}
          </dl>
        </details>
      )}
    </div>
  )
}

function NormalizedAnnotation({ message }) {
  const [open, setOpen] = useState(false)
  const [annotation, setAnnotation] = useState(message.annotation || { revision: 0, important: false, sentiment: '', disputed: false, notes: '' })
  const [loaded, setLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  async function toggle() {
    const next = !open
    setOpen(next)
    if (!next || loaded) return
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.get('/v1/sms/annotation', { params: { message_id: message.id } })
      setAnnotation(data)
      setLoaded(true)
      setSaved(false)
    } catch {
      setError('Could not load annotation. Retry by closing and reopening this control.')
    } finally {
      setBusy(false)
    }
  }

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { data } = await axios.patch('/v1/sms/annotation', {
        message_id: message.id,
        expected_revision: annotation.revision,
        important: annotation.important,
        sentiment: annotation.sentiment,
        disputed: annotation.disputed,
        notes: annotation.notes,
      })
      setAnnotation(data)
      setLoaded(true)
      setSaved(true)
    } catch {
      setError('Could not save annotation. Your edits are still here; retry Save.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="sbv-annotation">
      {annotation.important && <span className="badge bg-warning text-dark me-1">Important</span>}
      {annotation.disputed && <span className="badge bg-danger me-1">Later contradicted</span>}
      <button type="button" className="sbv-message-action" aria-expanded={open} onClick={toggle}>
        Note / Flag
      </button>
      {open && <form className="border rounded p-2 mt-2" onSubmit={save}>
        {busy && <span role="status" className="small">Loading or saving…</span>}
        {error && <p role="alert" className="small text-danger mb-2">{error}</p>}
        {loaded && <>
          <label className="form-check"><input className="form-check-input" type="checkbox" checked={annotation.important} onChange={e => setAnnotation(a => ({ ...a, important: e.target.checked }))} /> <span className="form-check-label">Important</span></label>
          <label className="form-label small mb-1">Sentiment<select className="form-select form-select-sm" value={annotation.sentiment} onChange={e => setAnnotation(a => ({ ...a, sentiment: e.target.value }))}><option value="">None</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select></label>
          <label className="form-check"><input className="form-check-input" type="checkbox" checked={annotation.disputed} onChange={e => setAnnotation(a => ({ ...a, disputed: e.target.checked }))} /> <span className="form-check-label">Later contradicted</span></label>
          <label className="form-label small mb-1">Notes<textarea className="form-control form-control-sm" rows="2" value={annotation.notes} onChange={e => setAnnotation(a => ({ ...a, notes: e.target.value }))} /></label>
          <button className="btn btn-sm btn-primary" disabled={busy}>Save annotation</button>
          {saved && <span role="status" className="small text-success ms-2">Saved</span>}
        </>}
      </form>}
    </div>
  )
}

const LOAD_SIZES = [75, 150, 250]

function MessageThread({ conversation, startDate, endDate, messageLimit, matterId, conversationKeyRule, messagesUrl, timelineUrl, timelineTotal, tableSelector, messageTableId }) {
  const [printSelection, setPrintSelection] = useState(new Set())
  const [exportBusy, setExportBusy] = useState(false)
  const [exportError, setExportError] = useState('')

  const handlePrintSelected = async () => {
    if (!messageTableId || !printSelection.size || exportBusy) return
    setExportError('')
    const popup = window.open('', '_blank')
    if (!popup) {
      setExportError('Allow popups to open the selected-message print preview.')
      return
    }
    popup.opener = null
    setExportBusy(true)
    try {
      const res = await fetch('/v1/sms/exports', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(selectedMessageExport(messageTableId, printSelection)),
      })
      if (!res.ok) throw new Error('Could not create a selected-message export.')
      const data = await res.json()
      popup.location.replace(selectedMessagePrintPath(data.export_id))
    } catch (error) {
      popup.close()
      setExportError(error instanceof Error ? error.message : 'Selected-message export failed.')
    } finally {
      setExportBusy(false)
    }
  }
  const messageEndpoint = messagesUrl || (API_BASE + '/messages')
  const [readError, setReadError] = useState('')
  const { resolvedTheme } = useTheme()
  const isDark = resolvedTheme === 'dark'
  const location = useLocation()
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [loadingNewer, setLoadingNewer] = useState(false)
  const [offset, setOffset] = useState(0)
  const [tailOffset, setTailOffset] = useState(0)
  const [totalCount, setTotalCount] = useState(0)
  const [highlightedMessageId, setHighlightedMessageId] = useState(null)
  const [isPreprintingMedia, setIsPreprintingMedia] = useState(false)
  const [showMediaOnly, setShowMediaOnly] = useState(false)
  // Intake source only: which copy of this conversation is shown, Intake or Analysis
  const [copy, setCopy] = useState('intake')
  const messageRefs = useRef({})
  const printTriggeredRef = useRef(false)
  const scrollContainerRef = useRef(null)
  const suppressAutoScrollRef = useRef(false)
  const scrollToItemIdRef = useRef(null)
  const [batchSize, setBatchSize] = useState(LOAD_SIZES[0])
  const [page, setPage] = useState({ offset: 0 })
  const [timelineOffset, setTimelineOffset] = useState(0)
  const endOffset = timelineOffset + items.length
  const anchor = useRef(null)
  const jump = offset => setPage({ offset })
  useEffect(() => {
    if (timelineUrl && timelineTotal != null && timelineTotal < timelineOffset + items.length) jump(0)
  }, [timelineUrl, timelineTotal])
  const loadMore = event => {
    const view = event.currentTarget
    if (loading || readError || !items.length || endOffset >= timelineCount) return
    if (view.scrollHeight - view.scrollTop - view.clientHeight <= view.clientHeight / 2) {
      setPage({ offset: endOffset, append: true })
    }
  }

  useLayoutEffect(() => {
    const view = scrollContainerRef.current
    if (!view || !anchor.current) return
    const { element, top } = anchor.current
    anchor.current = null
    if (element?.isConnected) view.scrollTop += element.getBoundingClientRect().top - top
    else view.scrollTop = 0
  }, [items])
  const [timelineCount, setTimelineCount] = useState(timelineTotal || 0)
  const [draftFrom, setDraftFrom] = useState('')
  const [mode, setMode] = useState('standard')
  const [draftQuery, setDraftQuery] = useState('')
  const [filter, setFilter] = useState({ from: '', mode: 'standard', q: '' })
  const pagedReader = Boolean(timelineUrl || messagesUrl)

  useEffect(() => {
    if (!pagedReader || (messagesUrl && !conversation)) return
    const controller = new AbortController()
    setLoading(true)
    setReadError('')
    axios.get(timelineUrl || messagesUrl, {
      params: {
        limit: batchSize, offset: page.offset,
        from: easternMidnight(filter.from), mode: filter.q ? filter.mode : undefined, q: filter.q || undefined,
        ...(messagesUrl && conversation ? { address: conversation.address, type: conversation.type } : {}),
      },
      signal: controller.signal,
    }).then(({ data }) => {
      if (controller.signal.aborted) return
      const rows = timelineUrl ? data.items.map(message => ({ type: 'message', message })) : data.items
      const append = page.append && page.offset === endOffset
      // Bound mounted media while retaining the preceding batch as a scroll anchor.
      const kept = append ? items.slice(-batchSize) : []
      const element = messageRefs.current[kept.at(-1)?.message?.id]
      anchor.current = { element, top: element?.getBoundingClientRect().top }
      setTimelineOffset(page.offset - kept.length)
      setItems([...kept, ...rows])
      setTimelineCount(data.total ?? timelineTotal ?? 0)
      if (messagesUrl) setOffset(page.offset)
    }).catch(error => {
      if (!axios.isCancel(error)) {
        setReadError('Couldn’t load this page of messages. Reload to retry.')
        if (!page.append) {
          setItems([])
          setTimelineCount(0)
        }
      }
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [pagedReader, timelineUrl, messagesUrl, conversation, page, batchSize, filter, timelineTotal])

  useEffect(() => { setPage(current => current.offset ? { offset: 0 } : current) }, [timelineUrl, filter, conversation])

  useEffect(() => {
    if (pagedReader) return
    setReadError('')
    if (conversation) {
      setOffset(0)
      setTailOffset(0)
      setTotalCount(0)
      setItems([])
      fetchItems()
      setShowMediaOnly(false)
      setCopy('intake')
    } else {
      setItems([])
      setOffset(0)
      setTailOffset(0)
      setTotalCount(0)
    }
  }, [conversation, startDate, endDate, messageLimit, messagesUrl, timelineUrl, pagedReader])

  // After loading older items, scroll to the first new item so the user sees
  // where the new content starts.
  useLayoutEffect(() => {
    if (scrollToItemIdRef.current !== null) {
      const el = messageRefs.current[scrollToItemIdRef.current]
      if (el) {
        el.scrollIntoView({ block: 'start' })
      }
      scrollToItemIdRef.current = null
    }
  })

  // Scroll to specific message if messageId is in URL
  useEffect(() => {
    if (pagedReader) return
    if (items.length > 0) {
      const params = new URLSearchParams(location.search)
      const messageId = params.get('messageId')

      if (messageId) {
        setHighlightedMessageId(messageId)
        if (messageRefs.current[messageId]) {
          const element = messageRefs.current[messageId]

          // Function to wait for media in an element to load
          const waitForMediaInElement = (elem) => {
            const images = Array.from(elem.querySelectorAll('img'))
            const videos = Array.from(elem.querySelectorAll('video'))
            const audios = Array.from(elem.querySelectorAll('audio'))
            const media = [...images, ...videos, ...audios]

            if (media.length === 0) {
              return Promise.resolve()
            }

            const mediaPromises = media.map(mediaElement => {
              if (mediaElement.complete || mediaElement.readyState >= 2) {
                return Promise.resolve()
              }
              return new Promise((resolve) => {
                mediaElement.addEventListener('load', resolve, { once: true })
                mediaElement.addEventListener('loadeddata', resolve, { once: true })
                mediaElement.addEventListener('error', resolve, { once: true })
                setTimeout(resolve, 3000)
              })
            })

            return Promise.all(mediaPromises)
          }

          // Function to perform the scroll
          const scrollToElement = () => {
            element.scrollIntoView({
              behavior: 'smooth',
              block: 'center'
            })
          }

          // Multi-stage scroll approach:
          // 1. Initial scroll to get element near viewport (triggers lazy loading)
          // 2. Wait for lazy-loaded media
          // 3. Final scroll to correct position
          setTimeout(() => {
            // First scroll - instant to trigger lazy loading
            element.scrollIntoView({
              behavior: 'instant',
              block: 'center'
            })

            // Wait a bit for lazy loading to trigger
            setTimeout(() => {
              // Wait for media to load
              waitForMediaInElement(element).then(() => {
                // Final smooth scroll to correct position
                scrollToElement()

                // Re-scroll after a delay to handle any late-loading media
                setTimeout(scrollToElement, 500)
                setTimeout(scrollToElement, 1500)
              })
            }, 200)
          }, 100)
        }
      } else {
        setHighlightedMessageId(null)
      }
    }
  }, [items, location.search, pagedReader])

  // Automatically scroll to the last message when opening a conversation
  useEffect(() => {
    if (pagedReader) return
    if (suppressAutoScrollRef.current) {
      suppressAutoScrollRef.current = false
      return
    }

    if (items.length > 0) {
      const params = new URLSearchParams(location.search)
      const messageId = params.get('messageId')

      // Only auto-scroll if there's no specific messageId in the URL
      if (!messageId) {
        // Find the last message (not a call) to scroll to
        const lastItem = items[items.length - 1]
        let lastMessageId = null

        // Handle ActivityItem format vs direct Message format
        if (lastItem.type === 'message' && lastItem.message) {
          lastMessageId = lastItem.message.id
        } else if (lastItem.type === 'call') {
          // If last item is a call, find the last message before it
          for (let i = items.length - 1; i >= 0; i--) {
            if (items[i].type === 'message' && items[i].message) {
              lastMessageId = items[i].message.id
              break
            }
          }
        } else if (lastItem.id) {
          // Direct message format
          lastMessageId = lastItem.id
        }

        if (lastMessageId && messageRefs.current[lastMessageId]) {
          const element = messageRefs.current[lastMessageId]

          // Function to wait for media in an element to load
          const waitForMediaInElement = (elem) => {
            const images = Array.from(elem.querySelectorAll('img'))
            const videos = Array.from(elem.querySelectorAll('video'))
            const audios = Array.from(elem.querySelectorAll('audio'))
            const media = [...images, ...videos, ...audios]

            if (media.length === 0) {
              return Promise.resolve()
            }

            const mediaPromises = media.map(mediaElement => {
              if (mediaElement.complete || mediaElement.readyState >= 2) {
                return Promise.resolve()
              }
              return new Promise((resolve) => {
                mediaElement.addEventListener('load', resolve, { once: true })
                mediaElement.addEventListener('loadeddata', resolve, { once: true })
                mediaElement.addEventListener('error', resolve, { once: true })
                setTimeout(resolve, 3000)
              })
            })

            return Promise.all(mediaPromises)
          }

          // Function to perform the scroll
          const scrollToElement = () => {
            element.scrollIntoView({
              behavior: 'instant',
              block: 'end'
            })
          }

          // Scroll to last message after a short delay to ensure rendering is complete
          setTimeout(() => {
            // First scroll to trigger lazy loading if needed
            scrollToElement()

            // Wait for media to load, then scroll again
            setTimeout(() => {
              waitForMediaInElement(element).then(() => {
                scrollToElement()
                // Re-scroll after a delay to handle any late-loading media
                setTimeout(scrollToElement, 300)
              })
            }, 100)
          }, 100)
        }
      }
    }
  }, [items, location.search, timelineUrl])

  // Handle print: load all media before showing print dialog
  useEffect(() => {
    const handleBeforePrint = (e) => {
      // If we're already loading media for print, let it proceed
      if (printTriggeredRef.current) {
        return
      }

      // Prevent default print dialog
      e.preventDefault()
      printTriggeredRef.current = true
      setIsPreprintingMedia(true)

      // Trigger beforeprint event on all LazyMedia components to load them
      const printEvent = new Event('beforeprint')
      window.dispatchEvent(printEvent)

      // Wait a bit for all media to start loading, then open print dialog
      setTimeout(() => {
        setIsPreprintingMedia(false)
        printTriggeredRef.current = false
        window.print()
      }, 1500) // Give media 1.5 seconds to load
    }

    const handleKeyDown = (e) => {
      // Intercept Ctrl+P / Cmd+P
      if ((e.ctrlKey || e.metaKey) && e.key === 'p') {
        e.preventDefault()
        handleBeforePrint(e)
      }
    }

    window.addEventListener('keydown', handleKeyDown)

    return () => {
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [])

  const fetchItems = async () => {
    setLoading(true)
    try {
      const limit = messageLimit || 100000
      const params = {
        address: conversation.address,
        type: conversation.type,
        limit,
        offset: 0,
      }
      if (startDate) params.start = startDate.toISOString()
      if (endDate) params.end = endDate.toISOString()

      // Fetch with offset 0 first to get the total count, then re-fetch the last page
      const probe = await axios.get(messageEndpoint, { params })
      const total = probe.data.total || 0
      setTotalCount(total)

      // If all messages fit in one page, we're done
      if (total <= limit) {
        setOffset(0)
        setItems(probe.data.items || [])
        return
      }

      // Otherwise fetch the last page so the most recent messages are shown
      const lastPageOffset = Math.max(0, total - limit)
      const lastPageParams = { ...params, offset: lastPageOffset }
      const response = await axios.get(messageEndpoint, { params: lastPageParams })
      setOffset(lastPageOffset)
      setItems(response.data.items || [])
    } catch (error) {
      console.error('Error fetching items:', error)
      setReadError('Couldn’t load messages. Choose the conversation again or reload to retry.')
    } finally {
      setLoading(false)
    }
  }

  const fetchOlderItems = async () => {
    const limit = messageLimit || 100000
    const newOffset = Math.max(0, offset - limit)
    // How many rows to fetch: exactly the gap between newOffset and current offset
    const fetchLimit = offset - newOffset
    setLoadingOlder(true)
    try {
      const params = {
        address: conversation.address,
        type: conversation.type,
        limit: fetchLimit,
        offset: newOffset,
      }
      if (startDate) params.start = startDate.toISOString()
      if (endDate) params.end = endDate.toISOString()

      const response = await axios.get(messageEndpoint, { params })
      const olderItems = response.data.items || []

      // Record the last new item's id so the layout effect can scroll to it —
      // user lands at the newest of the older messages and can scroll up from there
      const lastNewItem = olderItems[olderItems.length - 1]
      if (lastNewItem) {
        const msg = lastNewItem.type === 'message' ? lastNewItem.message : lastNewItem.call
        scrollToItemIdRef.current = msg?.id ?? lastNewItem.id
      }
      suppressAutoScrollRef.current = true

      const trimCount = olderItems.length
      setItems(prev => {
        const combined = [...olderItems, ...prev]
        return (trimCount > 0 && combined.length > trimCount)
          ? combined.slice(0, combined.length - trimCount)
          : combined
      })
      setOffset(newOffset)
      setTailOffset(to => to + trimCount)
    } catch (error) {
      console.error('Error fetching older items:', error)
      setReadError('Couldn’t load messages. Choose the conversation again or reload to retry.')
    } finally {
      setLoadingOlder(false)
    }
  }

  const fetchNewerItems = async () => {
    const limit = messageLimit || 100000
    // tailOffset is the DB offset of the first trimmed row; fetch up to limit rows from there
    const fetchLimit = Math.min(limit, tailOffset)
    const fetchOffset = tailOffset - fetchLimit
    setLoadingNewer(true)
    try {
      const params = {
        address: conversation.address,
        type: conversation.type,
        limit: fetchLimit,
        offset: fetchOffset,
      }
      if (startDate) params.start = startDate.toISOString()
      if (endDate) params.end = endDate.toISOString()

      const response = await axios.get(messageEndpoint, { params })
      const newerItems = response.data.items || []

      setTailOffset(fetchOffset)
      setItems(prev => {
        const combined = [...prev, ...newerItems]
        // Trim the same number of rows from the head to keep memory bounded
        const trimCount = newerItems.length
        if (trimCount > 0 && combined.length > trimCount) {
          setOffset(o => o + trimCount)
          return combined.slice(trimCount)
        }
        return combined
      })
    } catch (error) {
      console.error('Error fetching newer items:', error)
      setReadError('Couldn’t load messages. Choose the conversation again or reload to retry.')
    } finally {
      setLoadingNewer(false)
    }
  }

  const handleExportPDF = () => {
    // Build URL parameters for print view
    const params = new URLSearchParams()
    if (startDate) params.set('start', startDate.toISOString())
    if (endDate) params.set('end', endDate.toISOString())

    // Open print view in new window
    const queryString = params.toString()
    const printUrl = `/conversation/${encodeURIComponent(conversation.address)}/print${queryString ? '?' + queryString : ''}`
    window.open(printUrl, '_blank', 'width=1024,height=768')
  }

  const formatTime = (date) => {
    const parsed = new Date(date)
    if (date == null || Number.isNaN(parsed.getTime())) return 'Time unavailable'
    return messagesUrl || timelineUrl ? easternTime.format(parsed) : format(parsed, 'MMM d, yyyy h:mm a')
  }

  const formatDuration = (seconds) => {
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }


  const getDisplayName = (conv) => {
    // If we have a valid subject, use it when contact_name is empty, "(Unknown)", or looks like an 8-digit number
    if (conv.subject && shouldDisplaySubject(conv.subject)) {
      if (!conv.contact_name || conv.contact_name === '(Unknown)' || /^\d{8}$/.test(conv.contact_name)) {
        return conv.subject
      }
    }
    // If contact_name is empty, null, or "(Unknown)", use formatted phone number
    if (!conv.contact_name || conv.contact_name === '(Unknown)') {
      return formatConversationAddress(conv.address)
    }
    return conv.contact_name
  }

  const shouldDisplaySubject = (subject) => {
    if (!subject) return false
    // Filter out protocol buffer/RCS subjects
    if (subject.startsWith('proto:')) return false
    return true
  }

  const getCallTypeInfo = (type) => {
    switch (type) {
      case 1: return { label: 'Incoming', color: 'text-success', bgColor: 'bg-success', icon: '↓' }
      case 2: return { label: 'Outgoing', color: 'text-primary', bgColor: 'bg-primary', icon: '↑' }
      case 3: return { label: 'Missed', color: 'text-danger', bgColor: 'bg-danger', icon: '✕' }
      case 4: return { label: 'Voicemail', color: 'text-info', bgColor: 'bg-info', icon: '⊙' }
      case 5: return { label: 'Rejected', color: 'text-warning', bgColor: 'bg-warning', icon: '✕' }
      case 6: return { label: 'Refused', color: 'text-secondary', bgColor: 'bg-secondary', icon: '✕' }
      default: return { label: 'Call', color: 'text-secondary', bgColor: 'bg-secondary', icon: '○' }
    }
  }

  // Check if conversation is a group conversation
  // Handle both ActivityItem format (items[0].message) and direct Message format (items[0])
  const isGroupConversation = items.length > 0 && (() => {
    const firstItem = items[0]
    // ActivityItem format: check message.addresses
    if (firstItem.type === 'message' && firstItem.message) {
      return firstItem.message.addresses && firstItem.message.addresses.length > 1
    }
    // Direct Message format: check addresses directly
    return firstItem.addresses && firstItem.addresses.length > 1
  })()

  // Get sender display name for a message
  const getSenderDisplayName = (message) => {
    // For received messages, use the sender field if available
    let senderPhone = message.sender

    // If sender is empty, try to extract from addresses array
    // (exclude any number that might be "me" - this is a received message so sender is someone else)
    if (!senderPhone && message.addresses && message.addresses.length > 0) {
      // For now, use the first address as the sender
      // In the future, we could exclude the current user's number
      senderPhone = message.addresses[0]
    }

    // If sender contains comma-separated numbers (shouldn't happen, but handle it),
    // extract only the first one
    if (senderPhone && senderPhone.includes(',')) {
      senderPhone = senderPhone.split(',')[0].trim()
    }

    if (!senderPhone) return 'Unknown'

    // Format as a single phone number (not as a group)
    return formatSinglePhoneNumber(senderPhone)
  }

  if (!conversation && !timelineUrl) {
    return (
      <div className="d-flex align-items-center justify-content-center h-100 text-body-secondary">
        <div className="text-center">
          <svg style={{width: '5rem', height: '5rem'}} className="mx-auto mb-3 text-secondary opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
          </svg>
          <p className="h5 text-body-emphasis mb-2">Select a conversation</p>
          <p className="small mt-2">Choose a conversation from the list to view messages</p>
        </div>
      </div>
    )
  }

  if (loading && !pagedReader) {
    return (
      <div className="d-flex align-items-center justify-content-center h-100">
        <div className="text-center">
          <div className="spinner-border text-primary mb-3" role="status" style={{width: '3rem', height: '3rem'}}>
            <span className="visually-hidden">Loading...</span>
          </div>
          <p className="text-muted fw-medium">Loading messages...</p>
        </div>
      </div>
    )
  }

  const isCallLog = conversation?.type === 'call'

  return (
    <div className={pagedReader ? "d-flex flex-column h-100 sbv-table-thread" : "d-flex flex-column h-100"}>
      {/* Print preparation overlay */}
      {isPreprintingMedia && (
        <div
          className="position-fixed top-0 start-0 w-100 h-100 d-flex align-items-center justify-content-center"
          style={{
            backgroundColor: 'rgba(255, 255, 255, 0.95)',
            zIndex: 10000
          }}
        >
          <div className="text-center">
            <div className="spinner-border text-primary mb-3" role="status" style={{width: '3rem', height: '3rem'}}>
              <span className="visually-hidden">Loading media...</span>
            </div>
            <p className="h5 text-dark">Preparing conversation for printing...</p>
            <p className="text-muted small">Loading all images and media</p>
          </div>
        </div>
      )}

      {/* Thread Header */}
      <div className={pagedReader ? "sbv-table-toolbar" : "bg-body-tertiary border-bottom p-2 p-md-4 shadow-sm"}>
        <div className="d-flex align-items-center gap-2 gap-md-3">
          {!pagedReader && <div className="p-2 p-md-3 rounded-circle bg-primary bg-gradient shadow">
            {isCallLog ? (
              <svg style={{width: '1.25rem', height: '1.25rem'}} className="text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z" />
              </svg>
            ) : (
              <svg style={{width: '1.25rem', height: '1.25rem'}} className="text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
            )}
          </div>}
          <div className="flex-fill sbv-thread-heading">
            {tableSelector ?? <h2 className="thread-header-title fw-bold mb-1">
              {timelineUrl ? 'Message timeline' : getDisplayName(conversation)}
            </h2>}
            {pagedReader && <form className="sbv-table-filters" onSubmit={event => { event.preventDefault(); setFilter({ from: draftFrom, mode, q: draftQuery.trim() }); jump(0) }}>
              <label className="sbv-table-search"><input type="search" aria-label="Search messages" placeholder="Search messages" className="form-control form-control-sm" value={draftQuery} onChange={event => setDraftQuery(event.target.value)} /></label>
              <label className="date-field">Jump to date<input aria-label="Jump to date (Eastern)" className="form-control form-control-sm" type="date" value={draftFrom} onChange={event => setDraftFrom(event.target.value)} /></label>
              <select className="form-select form-select-sm w-auto" aria-label="Messages per load"
                  value={batchSize} onChange={event => { setBatchSize(Number(event.target.value)); jump(timelineOffset) }}>
                  {LOAD_SIZES.map(size => <option key={size} value={size}>{size}</option>)}
                </select>
              <span className="search-modes" role="radiogroup" aria-label="Search mode">
                {['standard', 'fuzzy'].map(value => <label key={value}>
                  <input type="radio" name="search-mode" value={value} checked={mode === value} onChange={() => setMode(value)} />
                  {value === 'fuzzy' ? 'Fuzzy' : 'Standard'}
                </label>)}
              </span>
              <button className="btn btn-sm btn-primary">Search</button>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => { setDraftFrom(''); setMode('standard'); setDraftQuery(''); setFilter({ from: '', mode: 'standard', q: '' }); jump(0) }}>Clear</button>
            </form>}
            {/* Display phone numbers for conversations with addresses */}
            {!timelineUrl && !isCallLog && items.length > 0 && (() => {
              const firstItem = items[0]
              // Get addresses from either ActivityItem.message or direct Message
              const addresses = (firstItem.type === 'message' && firstItem.message)
                ? firstItem.message.addresses
                : firstItem.addresses
              return addresses && addresses.length > 0 && (
                <div className="thread-number text-muted">
                  {addresses.map((addr, idx) => (
                    <span key={idx}>
                      {formatConversationAddress(addr)}
                      {idx < addresses.length - 1 ? ', ' : ''}
                    </span>
                  ))}
                </div>
              )
            })()}
            {pagedReader ? (
              <nav className="sbv-table-pagination" aria-label="Message pages">
                <span className="small text-muted" aria-live="polite">{timelineCount.toLocaleString()} messages · {items.length ? `${timelineOffset + 1}–${timelineOffset + items.length}` : '0'} shown</span>

                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={loading || !timelineOffset} onClick={() => jump(0)} aria-label="First page" title="First page">⇤</button>
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={loading || !timelineOffset} onClick={() => jump(Math.max(0, timelineOffset - batchSize))} aria-label="Previous page" title="Previous page">‹</button>
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={loading || endOffset >= timelineCount} onClick={() => jump(endOffset)} aria-label="Next page" title="Next page">›</button>
                <button type="button" className="btn btn-sm btn-outline-secondary" disabled={loading || endOffset >= timelineCount} onClick={() => jump(Math.floor(Math.max(0, timelineCount - 1) / batchSize) * batchSize)} aria-label="Last page" title="Last page">⇥</button>
              </nav>
            ) : <div className="d-flex align-items-center gap-2">
              <span className="badge bg-primary" style={{fontSize: '0.7rem'}}>
                {totalCount > items.length
                  ? (() => {
                      const end = totalCount - tailOffset
                      const start = end - items.length + 1
                      return `${isCallLog ? 'call' : 'message'}s ${start}–${end} of ${totalCount}`
                    })()
                  : `${items.length} ${isCallLog ? 'call' : 'message'}${items.length !== 1 ? 's' : ''}`
                }
              </span>
            </div>}
          </div>
          {!timelineUrl && <div className="d-flex gap-2">
            {!messagesUrl && intakePins && (
              <div className="btn-group btn-group-sm" role="group" aria-label="Copy shown">
                {[['intake', 'Intake'], ['analysis', 'Analysis']].map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    className={`btn ${copy === value ? 'btn-primary' : 'btn-outline-primary'}`}
                    aria-pressed={copy === value}
                    onClick={() => setCopy(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
            {!messagesUrl && <button
              onClick={() => setShowMediaOnly(!showMediaOnly)}
              className={`btn btn-sm ${showMediaOnly ? 'btn-primary' : 'btn-outline-primary'} d-flex align-items-center gap-1`}
              title={showMediaOnly ? "Show all messages" : "Show photos only"}
            >
              <svg style={{width: '1rem', height: '1rem'}} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <span className="d-none d-md-inline">{showMediaOnly ? 'Show All' : 'Photos'}</span>
            </button>}
            {!messagesUrl && !intakePins && <button
              onClick={handleExportPDF}
              className="btn btn-sm btn-outline-primary d-flex align-items-center gap-1"
              title="Export as PDF"
            >
              <svg style={{width: '1rem', height: '1rem'}} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
              </svg>
              <span className="d-none d-md-inline">Export PDF</span>
            </button>}
          </div>}
        </div>
      </div>

      {messageTableId && (printSelection.size > 0 || exportError) && (
        <div className="d-flex align-items-center gap-2 px-2 py-1">
            {messageTableId && printSelection.size > 0 && <button
              onClick={handlePrintSelected}
              disabled={exportBusy}
              className="btn btn-sm btn-success d-flex align-items-center gap-1"
              title="Print selected messages"
            >
              <svg style={{width: '1rem', height: '1rem'}} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4a2 2 0 00-2-2H9a2 2 0 00-2 2v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z" />
              </svg>
              <span>Print {printSelection.size}</span>
            </button>}
          {printSelection.size > 0 && <button type="button" className="btn btn-sm btn-outline-secondary" onClick={() => setPrintSelection(new Set())}>Clear selection</button>}
          {exportError && <span role="alert" className="small text-danger">{exportError}</span>}
        </div>
      )}

      {/* Content */}
      <div ref={scrollContainerRef} onScroll={pagedReader ? loadMore : undefined} className={pagedReader ? "sbv-table-content flex-fill overflow-auto" : "flex-fill overflow-auto p-2 p-md-4 bg-body-secondary"} aria-busy={pagedReader ? loading : undefined}>
        {readError && <p role="alert" className="alert alert-danger">{readError}</p>}
        {pagedReader && loading && !page.append && <p role="status" className="text-muted">Loading messages…</p>}
        {pagedReader && !loading && !readError && items.length === 0 && <p>No matching messages.</p>}
        {!timelineUrl && !messagesUrl && intakePins && copy === 'analysis' ? (
          // The Analysis copy of the same conversation, matched by the same pins
          <AnalysisCopy key={conversation.address} conversation={conversation} matterId={matterId}
            conversationKeyRule={conversationKeyRule} />
        ) : showMediaOnly && !isCallLog ? (
          // Media Grid View
          <MediaGrid conversation={conversation} startDate={startDate} endDate={endDate} />
        ) : isCallLog ? (
          // Call Log View
          <div className="d-flex flex-column gap-3">
            {items.map((call) => {
              const typeInfo = getCallTypeInfo(call.type)
              return (
                <div
                  key={call.id}
                  className="card shadow-sm border-2"
                >
                  <div className="card-body">
                    <div className="d-flex align-items-center justify-content-between">
                      <div className="d-flex align-items-center gap-3">
                        <div className={`p-3 rounded-circle ${typeInfo.bgColor} bg-opacity-10`}>
                          <span className={`fs-4 ${typeInfo.color}`}>
                            {typeInfo.icon}
                          </span>
                        </div>
                        <div>
                          <div className={`fw-semibold ${typeInfo.color}`}>
                            {typeInfo.label} Call
                          </div>
                          <div className="small text-muted mt-1 d-flex align-items-center gap-1">
                            <svg style={{width: '1rem', height: '1rem'}} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                            </svg>
                            {formatTime(call.date)}
                          </div>
                        </div>
                      </div>
                      <div className="text-end">
                        <div className="h5 fw-bold mb-0">
                          {formatDuration(call.duration)}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        ) : (
          // Unified Message and Call View
          <div className="d-flex flex-column gap-1">
            {/* Load older messages button */}
            {!pagedReader && offset > 0 && (
              <div className="d-flex justify-content-center mb-2">
                <button
                  className="btn btn-sm btn-outline-secondary"
                  onClick={fetchOlderItems}
                  disabled={loadingOlder}
                >
                  {loadingOlder ? (
                    <>
                      <span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                      Loading...
                    </>
                  ) : (
                    `↑ Load older messages`
                  )}
                </button>
              </div>
            )}
            {items.map((item) => {
              const isActivityItem = item.type === 'message' || item.type === 'call'
              const isCall = isActivityItem && item.type === 'call'
              const message = isActivityItem ? item.message : item
              const call = isActivityItem ? item.call : null

              if (isCall && call) {
                // Compact call representation - inline with messages
                const typeInfo = getCallTypeInfo(call.type)
                return (
                  <div key={`call-${call.id}`} className="d-flex justify-content-center my-1">
                    <div className="badge bg-body-secondary text-body-emphasis border px-3 py-2 d-flex align-items-center gap-2" style={{fontSize: '0.75rem'}}>
                      <span className={typeInfo.color} style={{fontSize: '1rem'}}>{typeInfo.icon}</span>
                      <span className={`fw-semibold ${typeInfo.color}`}>{typeInfo.label} call</span>
                      <span className="text-muted">·</span>
                      <span className="text-muted">{formatTime(call.date)}</span>
                      {call.duration > 0 && (
                        <>
                          <span className="text-muted">·</span>
                          <span className="text-muted">{formatDuration(call.duration)}</span>
                        </>
                      )}
                    </div>
                  </div>
                )
              }

              // Message rendering
              if (!message) return null

              // Intake records carry the source-native direction (07 B0 fn::sbr_direction)
              const isSent = message.direction ? message.direction === 'sent' : message.type === 2
              const isHighlighted = highlightedMessageId === String(message.id)
              const isMessenger = conversationKeyRule === 'messenger-adopted-thread-v1'
              const showSenderLabel = timelineUrl ? Boolean(message.sender) : isMessenger || (isGroupConversation && !isSent)

              const selectable = recordBelongsToTable(message.id, messageTableId)
              const isSelected = selectable && printSelection.has(message.id)

              return (
                <div
                  key={message.id}
                  className={`d-flex align-items-start ${isSent ? 'justify-content-end' : 'justify-content-start'}`}
                >
                  {selectable && <input
                    type="checkbox"
                    aria-label="Select message for printing"
                    className="form-check-input flex-shrink-0 m-2"
                    checked={isSelected}
                    onChange={() => setPrintSelection(prev => {
                      const next = new Set(prev);
                      if (next.has(message.id)) next.delete(message.id);
                      else next.add(message.id);
                      return next;
                    })}
                  />}
                  <div className={pagedReader ? "sbv-table-message" : undefined}
                    style={message.media_type?.startsWith('audio/') ? { width: '90%' } : { maxWidth: timelineUrl ? '90%' : '70%' }}>
                    {/* Sender label for received messages in group conversations */}
                    {showSenderLabel && !timelineUrl && (
                      <div className="small text-muted mb-1 ms-2" style={{ fontSize: '0.7rem' }}>
                        {timelineUrl ? message.sender : isMessenger ? (message.sender || 'Unknown sender') : getSenderDisplayName(message)}
                      </div>
                    )}
                    <div
                      ref={el => { if (el) messageRefs.current[message.id] = el; else delete messageRefs.current[message.id] }}
                      className={`card ${pagedReader ? "sbv-table-bubble" : "shadow-sm"} ${
                        isSent
                          ? 'bg-primary text-white'
                          : isDark
                            ? 'bg-body-tertiary text-body'
                            : 'bg-white'
                      } ${
                        isHighlighted
                          ? 'border-warning border-3'
                          : pagedReader ? 'border' : 'border-2'
                      }`}
                      style={{
                        padding: pagedReader ? 0 : '0.5em',
                        position: 'relative'
                      }}
                    >
                      <div className={pagedReader ? "card-body sbv-table-bubble-body" : "card-body py-1 px-2"}>
                        {timelineUrl && <strong className="sbv-row-sender">{message.sender || (isSent ? "Sent" : "Received")}</strong>}
                        <div className={timelineUrl ? "sbv-row-content" : undefined}>
                        {message.body && (
                          <div style={{whiteSpace: 'pre-wrap', wordBreak: 'break-word', fontSize: '0.875rem', lineHeight: '1.3'}}>
                            {message.body}
                          </div>
                        )}
                        {message.attachments?.length > 0 ? <div className={pagedReader ? "sbv-table-attachments" : undefined}>{message.attachments.map((attachment) => (
                          attachment.streamable && attachment.href && attachment.mime !== 'application/smil' ? (
                            <div key={attachment.media_id}>
                              {attachment.mime && (
                                <LazyMedia
                                  messageId={attachment.media_id}
                                  sourceUrl={attachment.href}
                                  mediaType={attachment.mime}
                                  compact={pagedReader}
                                  className="mt-1"
                                  alt={attachment.original_name || 'Attachment'}
                                />
                              )}
                              <a href={attachment.href} download className="sbv-table-download small d-inline-block">
                                Download {attachment.original_name || 'attachment'}
                              </a>
                            </div>
                          ) : (
                            <div key={attachment.media_id} className="small mt-1 opacity-75">
                              {attachment.original_name || 'attachment'} ({attachment.mime || 'unknown type'})
                              {attachment.streamable ? '' : ` is held as ${attachment.storage_class || 'an unknown locator'}; this viewer cannot stream it`}
                            </div>
                          )
                        ))}</div> : !message.attachments && message.media_type && (
                          <LazyMedia
                            messageId={message.id}
                            mediaType={message.media_type}
                            compact={pagedReader}
                            className="mt-1"
                            alt="MMS attachment"
                          />
                        )}
                        </div>
                        <div
                          className={`${pagedReader ? "sbv-table-time" : "mt-1"} d-flex flex-wrap align-items-center gap-1 ${
                            isSent ? 'text-white-50' : 'text-muted'
                          }`}
                          style={{fontSize: '0.75rem'}}
                        >
                          <svg style={{width: '0.7rem', height: '0.7rem'}} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                          {isMessenger && message.occurred_at_known === false
                            ? (message.metadata?.raw_timestamp || 'Time unavailable')
                            : formatTime(message.date)}
                          {message.box && message.box !== 'sent' && message.box !== 'received' && <span>· {message.box}</span>}
                          {message.attachment_failures?.length > 0 && <span>· {message.attachment_failures.length} attachment(s) did not decode</span>}
                          {message.status === 'rejected' && <span>· rejected by the parser: {message.status_reason}</span>}
                        </div>
                        {timelineUrl && (
                          <div className="sbv-message-actions">
                            <MessageSource message={message} />
                            <NormalizedAnnotation message={message} />
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )
            })}
            {/* Load newer messages button */}
            {!pagedReader && tailOffset > 0 && (
              <div className="d-flex justify-content-center mt-2">
                <button
                  className="btn btn-sm btn-outline-secondary"
                  onClick={fetchNewerItems}
                  disabled={loadingNewer}
                >
                  {loadingNewer ? (
                    <>
                      <span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                      Loading...
                    </>
                  ) : (
                    `↓ Load newer messages`
                  )}
                </button>
              </div>
            )}
          </div>
        )}
        {pagedReader && loading && page.append && <p role="status">Loading more messages…</p>}
      </div>
    </div>
  )
}

export default MessageThread
