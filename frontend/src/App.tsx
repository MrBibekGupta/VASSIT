
import { useEffect, useState, useRef } from 'react'
import type { FormEvent } from 'react'
import './style.css'
import {
  getConversations,
  startNewConversationApi,
  selectConversationApi,
  sendCommand,
  WS_URL,
  pauseVoice,
  resumeVoice,
  getVoiceStatus,
  getDiagnostic,
  getActiveService,
} from './api'
import type {
  Conversation,
  SearchResultItem,
  SocialPlatformStateData,
  ExtensionBridgeDiagnostic,
  ActiveServiceState,
} from './api'

type AssistantStatus =
  | 'starting'
  | 'waiting'
  | 'idle'
  | 'listening'
  | 'processing'
  | 'searching'
  | 'speaking'
  | 'paused'
  | 'error'
  | 'wake_detected'
  | 'recording_command'
  | 'transcribing'
  | 'understanding_intent'
  | 'resolving_context'
  | 'planning_multi_step'
  | 'executing_task'
  | 'awaiting_confirmation'
  | 'awaiting_clarification'
  | 'generating_response'

interface HeadlineItem {
  number: number
  title: string
  url?: string
  snippet?: string
  language?: string
}

interface OpenedPageItem {
  number?: number
  title: string
  url: string
}

interface MessageItem {
  id: string
  sender: 'user' | 'assistant' | 'system'
  text: string
  timestamp: string
  searchResults?: SearchResultItem[]
  headlines?: HeadlineItem[]
  openedPage?: OpenedPageItem
}

function currentTime() {
  return new Date().toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function createMessage(
  sender: MessageItem['sender'],
  text: string,
  searchResults?: SearchResultItem[],
  headlines?: HeadlineItem[],
  openedPage?: OpenedPageItem,
): MessageItem {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    sender,
    text,
    timestamp: currentTime(),
    searchResults,
    headlines,
    openedPage,
  }
}

interface MessengerDashboardState {
  platform?: string
  connected?: boolean
  messageState?: string
  recentConversations?: string[]
  selectedRecipient?: string
  recipientConfirmed?: boolean
  messageDraft?: string
  reelShareState?: string
  reelShareRecipient?: string
  reelShareCandidates?: string[]
  lastAction?: string
  lastActionVerified?: boolean
}

export default function App() {
  const [status, setStatus] = useState<AssistantStatus>('starting')
  const [transcript, setTranscript] = useState('')
  const [typedCommand, setTypedCommand] = useState('')
  const [, setMessengerState] = useState<MessengerDashboardState | null>(null)

  const [messages, setMessages] = useState<MessageItem[]>([
    {
      id: 'welcome',
      sender: 'assistant',
      text: 'Hello! How can I help you?',
      timestamp: currentTime(),
    },
  ])

  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [historySearch, setHistorySearch] = useState('')
  const [wsConnected, setWsConnected] = useState(false)
  const [activeTab, setActiveTab] = useState<
    'dashboard' | 'history' | 'features'
  >('dashboard')
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem('va_assist_sidebar_collapsed') === 'true'
    } catch {
      return false
    }
  })
  const [historyLoading, setHistoryLoading] = useState(false)

  const toggleSidebar = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev
      try {
        window.localStorage.setItem('va_assist_sidebar_collapsed', String(next))
      } catch {
        // Ignore storage errors
      }
      return next
    })
  }
  const [, setSocialState] = useState<SocialPlatformStateData | null>(null)
  const [extDiag, setExtDiag] = useState<ExtensionBridgeDiagnostic | null>(null)
  const [, setActiveService] = useState<ActiveServiceState | null>(null)

  const messagesEndRef = useRef<HTMLDivElement | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

  // Prevent a typed command from appearing twice when both
  // REST and WebSocket deliver its response.
  const pendingTypedCommandsRef = useRef<Set<string>>(new Set())
  const handledResponseKeysRef = useRef<Set<string>>(new Set())

  const [skip, setSkip] = useState(0)
  const [hasMore, setHasMore] = useState(false)

  const limit = 100

  // Convert backend status values into supported frontend states.
  function updateAssistantStatus(value: unknown) {
    const allowed: AssistantStatus[] = [
      'starting',
      'waiting',
      'idle',
      'listening',
      'processing',
      'searching',
      'speaking',
      'paused',
      'error',
      'wake_detected',
      'recording_command',
      'transcribing',
      'understanding_intent',
      'resolving_context',
      'planning_multi_step',
      'executing_task',
      'awaiting_confirmation',
      'awaiting_clarification',
      'generating_response',
    ]

    if (
      typeof value === 'string' &&
      allowed.includes(value as AssistantStatus)
    ) {
      setStatus(value as AssistantStatus)
    }
  }

  // Load conversation history from MongoDB.
  async function loadHistory(loadMore = false) {
    const currentSkip = loadMore ? skip : 0

    if (!loadMore) {
      setSkip(0)
    }

    setHistoryLoading(true)

    try {
      const items = await getConversations(currentSkip, limit)

      if (loadMore) {
        setConversations((prev) => [...prev, ...items])
      } else {
        setConversations(items)
      }

      setSkip(currentSkip + limit)
      setHasMore(items.length === limit)
    } catch (err) {
      console.error('Failed to load conversation history:', err)
    } finally {
      setHistoryLoading(false)
    }
  }

  // Automatically scroll to the newest message.
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: 'smooth',
    })
  }, [messages, status])

  // Connect to the Python backend and receive voice events.
  useEffect(() => {
    void loadHistory()

    let reconnectTimer: ReturnType<typeof setTimeout> | undefined
    let isUnmounted = false

    // Diagnostic polling loop
    const fetchDiag = () => {
      getDiagnostic()
        .then((res) => {
          if (!isUnmounted && res.extension_bridge) {
            setExtDiag(res.extension_bridge)
          }
        })
        .catch(() => {})
    }
    fetchDiag()
    const diagInterval = setInterval(fetchDiag, 4000)

    // Get active service status
    getActiveService()
      .then((svc) => {
        if (!isUnmounted && svc) {
          setActiveService(svc)
        }
      })
      .catch(() => {})

    // Get the backend's current voice status.
    getVoiceStatus()
      .then((result) => {
        if (!isUnmounted) {
          updateAssistantStatus(result.state)
        }
      })
      .catch((err) => {
        console.warn('Could not retrieve voice status:', err)
      })

    function connectWs() {
      if (isUnmounted) return

      try {
        const ws = new WebSocket(WS_URL)
        wsRef.current = ws

        ws.onopen = () => {
          if (isUnmounted) return

          setWsConnected(true)
          console.log('Connected to VA Assist WebSocket.')
        }

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data)

            // Handle active service state updates
            if (data.type === 'active_service' || data.active_service_id) {
              setActiveService({
                active_service_id: data.active_service_id || data.id,
                active_service_name: data.active_service_name || data.name,
                active_service_short_name: data.active_service_short_name || data.short_name,
                active_service_icon: data.active_service_icon || data.icon || '🎯',
                active_service_category: data.active_service_category || 'general',
                active_service_description: data.active_service_description || '',
                last_switch_time: data.last_switch_time || Date.now(),
                switch_reason: data.switch_reason || '',
                preserved_tasks: data.preserved_tasks || {},
              })
            }

            // Handle social platform state updates
            if (data.type === 'social_state' || data.socialState || data.messengerState) {
              const stateObj = (data.socialState || {}) as SocialPlatformStateData
              if (data.activeSocialPlatform) {
                stateObj.activePlatform = data.activeSocialPlatform
              }
              setSocialState(stateObj)
              if (data.messengerState) {
                setMessengerState(data.messengerState as MessengerDashboardState)
              }
            }

            // Handle conversation lifecycle events
            if (data.type === 'conversation_created') {
              const cId = data.conversation?.id || data.conversation?.conversationId
              if (cId) setActiveConversationId(cId)
              void loadHistory()
            } else if (data.type === 'new_conversation_ready') {
              setActiveConversationId(null)
              void loadHistory()
            }

            // Handle backend voice status updates.
            if (data.status) {
              updateAssistantStatus(data.status)
            } else if (data.state) {
              updateAssistantStatus(data.state)
            }

            // Handle wake-word events.
            if (data.type === 'wake_word') {
              setStatus('listening')
              setTranscript(
                'Wake word detected. Listening for your command...',
              )
            }

            // Handle voice or typed command responses.
            if (
              data.type === 'response' ||
              data.assistantResponse ||
              data.response
            ) {
              const userCmd = String(data.userCommand || '').trim()
              const response = String(
                data.assistantResponse || data.response || '',
              ).trim()

              const responseKey = `${userCmd}|||${response}`

              // Avoid processing the same response twice.
              if (handledResponseKeysRef.current.has(responseKey)) {
                return
              }

              handledResponseKeysRef.current.add(responseKey)

              // Keep the duplicate-protection entry temporarily.
              setTimeout(() => {
                handledResponseKeysRef.current.delete(responseKey)
              }, 10000)

              if (userCmd) {
                const isTypedCommand =
                  pendingTypedCommandsRef.current.has(userCmd)

                if (isTypedCommand) {
                  pendingTypedCommandsRef.current.delete(userCmd)
                } else {
                  setMessages((prev) => [
                    ...prev,
                    createMessage('user', userCmd),
                  ])
                }
              }

              const searchResults = Array.isArray(data.searchResults)
                ? (data.searchResults as SearchResultItem[])
                : undefined

              const headlines = Array.isArray(data.headlines)
                ? (data.headlines as HeadlineItem[])
                : Array.isArray(data.items)
                  ? (data.items as HeadlineItem[])
                  : undefined

              const openedPage = (data.openedPage as OpenedPageItem | undefined)

              if (response) {
                setMessages((prev) => {
                  let updated = prev
                  if (data.clearSearchResults || openedPage) {
                    updated = updated.map((m) =>
                      m.searchResults ? { ...m, searchResults: undefined } : m
                    )
                  }
                  return [
                    ...updated,
                    createMessage('assistant', response, searchResults, headlines, openedPage),
                  ]
                })

                setTranscript('')
              }

              // The Python backend handles saving conversations.
              // Refresh the history without saving a duplicate record.
              void loadHistory()
            }
          } catch (err) {
            console.error('WebSocket message error:', err)
          }
        }

        ws.onclose = () => {
          if (isUnmounted) return

          setWsConnected(false)

          if (wsRef.current === ws) {
            wsRef.current = null
          }

          reconnectTimer = setTimeout(connectWs, 3000)
        }

        ws.onerror = () => {
          ws.close()
        }
      } catch (err) {
        console.error('WebSocket connection error:', err)

        if (!isUnmounted) {
          reconnectTimer = setTimeout(connectWs, 3000)
        }
      }
    }

    connectWs()

    return () => {
      isUnmounted = true
      clearInterval(diagInterval)

      if (reconnectTimer) {
        clearTimeout(reconnectTimer)
      }

      wsRef.current?.close()
      wsRef.current = null
    }
  }, [])

  // Pause the backend voice assistant.
  async function handlePause() {
    try {
      await pauseVoice()
      setStatus('paused')
      setTranscript('Assistant paused.')
    } catch (err) {
      console.error('Could not pause assistant:', err)
    }
  }

  // Resume the backend voice assistant.
  async function handleResume() {
    try {
      await resumeVoice()
      setStatus('starting')
      setTranscript('Resuming automatic voice listening...')
    } catch (err) {
      console.error('Could not resume assistant:', err)
    }
  }

  // Submit a typed command as an optional backup.
  async function handleSendCommand(cmdText?: string) {
    const text = (cmdText ?? typedCommand).trim()

    if (!text || status === 'processing' || status === 'searching') return

    setTypedCommand('')
    setTranscript('Processing your typed command...')

    pendingTypedCommandsRef.current.add(text)

    setMessages((prev) => [
      ...prev,
      createMessage('user', text),
    ])

    setStatus('processing')

    try {
      const result = await sendCommand(text)
      const response = String(result.response || '').trim()
      const responseKey = `${text}|||${response}`

      // If WebSocket already delivered the response,
      // do not append it again.
      if (!handledResponseKeysRef.current.has(responseKey)) {
        handledResponseKeysRef.current.add(responseKey)

        setTimeout(() => {
          handledResponseKeysRef.current.delete(responseKey)
        }, 10000)

        if (result.socialState || result.activeSocialPlatform) {
          const stateObj = (result.socialState || {}) as SocialPlatformStateData
          if (result.activeSocialPlatform) {
            stateObj.activePlatform = result.activeSocialPlatform
          }
          setSocialState(stateObj)
        }

        const searchResults = Array.isArray(result.searchResults)
          ? (result.searchResults as SearchResultItem[])
          : undefined
        const headlines = Array.isArray(result.headlines)
          ? (result.headlines as HeadlineItem[])
          : undefined
        const openedPage = (result.openedPage as OpenedPageItem | undefined)

        setMessages((prev) => {
          let updated = prev
          if (result.clearSearchResults || openedPage) {
            updated = updated.map((m) =>
              m.searchResults ? { ...m, searchResults: undefined } : m
            )
          }
          return [
            ...updated,
            createMessage('assistant', response, searchResults, headlines, openedPage),
          ]
        })
      }

      pendingTypedCommandsRef.current.delete(text)
      setTranscript('')
      void loadHistory()
    } catch (err) {
      console.error('Command submission error:', err)

      pendingTypedCommandsRef.current.delete(text)

      setMessages((prev) => [
        ...prev,
        createMessage(
          'system',
          'Backend service is unavailable. Please ensure the Python server is running.',
        ),
      ])

      setStatus('error')
      setTranscript('Could not send the command.')
    }
  }

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault()
    void handleSendCommand()
  }

  // Clear the visible conversation and reset active conversation session
  async function startNewConversation() {
    try {
      await startNewConversationApi()
    } catch (e) {
      console.warn('Reset conversation endpoint notice:', e)
    }
    setActiveConversationId(null)
    setMessages([
      createMessage(
        'assistant',
        'New conversation started. How can I assist you?',
      ),
    ])
    setTranscript('')
    void loadHistory()
  }

  // Switch to an existing conversation and load its messages
  async function handleSelectConversation(convId: string) {
    try {
      const conv = await selectConversationApi(convId)
      setActiveConversationId(conv.id || conv.conversationId || convId)
      if (Array.isArray(conv.messages) && conv.messages.length > 0) {
        setMessages(
          conv.messages.map((m) =>
            createMessage(
              m.sender,
              m.text,
              m.extra?.searchResults as SearchResultItem[] | undefined,
            ),
          ),
        )
      } else {
        const msgs = []
        if (conv.userCommand) msgs.push(createMessage('user', conv.userCommand))
        if (conv.assistantResponse) msgs.push(createMessage('assistant', conv.assistantResponse))
        setMessages(msgs.length > 0 ? msgs : [
          createMessage('assistant', 'Conversation loaded. How can I assist you?'),
        ])
      }
      setActiveTab('dashboard')
    } catch (e) {
      console.error('Failed to select conversation:', e)
    }
  }

  const filteredHistory = conversations.filter(
    (conversation) =>
      (conversation.title && conversation.title.toLowerCase().includes(historySearch.toLowerCase())) ||
      (conversation.userCommand && conversation.userCommand.toLowerCase().includes(historySearch.toLowerCase())) ||
      (conversation.assistantResponse && conversation.assistantResponse.toLowerCase().includes(historySearch.toLowerCase())),
  )

  return (
    <div className={`app-container ${sidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      {/* Sidebar Navigation */}
      <aside className={`sidebar ${sidebarCollapsed ? 'collapsed' : ''}`}>
        <div className="brand">
          <div className="brand-icon">VA</div>
          {!sidebarCollapsed && (
            <div className="brand-text">
              <h2>VA Assist</h2>
              <span>Voice Assistant AI</span>
            </div>
          )}
        </div>

        <nav>
          <div className="nav-item-row">
            <button
              className={`nav-item ${
                activeTab === 'dashboard' ? 'active' : ''
              }`}
              onClick={() => setActiveTab('dashboard')}
              title="Dashboard"
            >
              <span className="nav-icon" aria-hidden="true">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="3" width="7" height="7" rx="1" />
                  <rect x="14" y="3" width="7" height="7" rx="1" />
                  <rect x="3" y="14" width="7" height="7" rx="1" />
                  <rect x="14" y="14" width="7" height="7" rx="1" />
                </svg>
              </span>
              {!sidebarCollapsed && <span className="nav-label">Dashboard</span>}
            </button>

            <button
              type="button"
              className="sidebar-toggle-btn"
              onClick={toggleSidebar}
              aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!sidebarCollapsed}
              title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              data-testid="sidebar-toggle"
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                style={{
                  transform: sidebarCollapsed ? 'rotate(180deg)' : 'rotate(0deg)',
                  transition: 'transform 0.25s ease',
                }}
              >
                <rect x="3" y="3" width="18" height="18" rx="2" />
                <line x1="9" y1="3" x2="9" y2="21" />
                <polyline points="15 15 12 12 15 9" />
              </svg>
            </button>
          </div>

          <button
            className={`nav-item ${
              activeTab === 'history' ? 'active' : ''
            }`}
            onClick={() => setActiveTab('history')}
            title={`History (${conversations.length})`}
          >
            <span className="nav-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="9" />
                <polyline points="12 7 12 12 15 14" />
              </svg>
            </span>
            {!sidebarCollapsed && (
              <span className="nav-label">History ({conversations.length})</span>
            )}
          </button>

          <button
            className={`nav-item ${
              activeTab === 'features' ? 'active' : ''
            }`}
            onClick={() => setActiveTab('features')}
            title="Features & Help"
          >
            <span className="nav-icon" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
              </svg>
            </span>
            {!sidebarCollapsed && <span className="nav-label">Features & Help</span>}
          </button>
        </nav>

        {/* Chat History Section */}
        {!sidebarCollapsed && (
          <div className="chat-history-sidebar">
            <div className="chat-history-sidebar-title">CHAT HISTORY</div>
            <div className="chat-history-sidebar-list">
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  className={`chat-history-sidebar-item ${
                    activeConversationId === conv.id ? 'active' : ''
                  }`}
                  onClick={() => void handleSelectConversation(conv.id)}
                  title={conv.title || conv.userCommand}
                >
                  <span className="chat-history-item-icon">💬</span>
                  <span className="chat-history-item-text">{conv.title || conv.userCommand}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="sidebar-footer">
          <button
            className="new-chat-btn"
            onClick={startNewConversation}
            title="Create New Conversation"
          >
            {sidebarCollapsed ? '+' : '+ Create New Conversation'}
          </button>

          <div
            className="system-pill"
            title={wsConnected ? 'Backend Connected' : 'Connecting...'}
          >
            <span
              className={`status-dot ${
                wsConnected ? 'online' : 'offline'
              }`}
            />
            {!sidebarCollapsed && (
              <span>
                {wsConnected ? 'Backend Connected' : 'Connecting...'}
              </span>
            )}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="main-content">
        <header className="top-header">
          <div className="header-status">
            <span className="assistant-badge">Maya v2.0</span>

            <span className={`live-state-pill ${status}`}>
              {status === 'starting' && '● Initializing voice assistant...'}
              {status === 'waiting' && '● Listening for "Hey Maya"...'}
              {status === 'idle' && '● Voice Assistant Active'}
              {status === 'listening' && '● Listening for your command...'}
              {status === 'processing' && '● Processing command...'}
              {status === 'searching' && '● Finding reliable information...'}
              {status === 'speaking' && '● Speaking response...'}
              {status === 'paused' && '● Assistant Paused'}
              {status === 'error' && '● Voice Assistant Error'}
              {status === 'wake_detected' && '● "Hey Maya" Detected'}
              {status === 'recording_command' && '● Recording instruction...'}
              {status === 'transcribing' && '● Transcribing audio...'}
              {status === 'understanding_intent' && '● Understanding intent...'}
              {status === 'resolving_context' && '● Resolving context...'}
              {status === 'planning_multi_step' && '● Planning multi-step tasks...'}
              {status === 'executing_task' && '● Executing task...'}
              {status === 'awaiting_confirmation' && '● Awaiting confirmation...'}
              {status === 'awaiting_clarification' && '● Awaiting clarification...'}
              {status === 'generating_response' && '● Formulating response...'}
            </span>
          </div>

          <div className="header-actions">
            <span
              className={`extension-status-pill ${extDiag?.connected ? 'connected' : 'disconnected'}`}
              title={
                extDiag?.connected
                  ? `Extension Active: Session ${extDiag.session_id || 'active'}, heartbeat ${extDiag.seconds_since_heartbeat ?? 0}s ago`
                  : `Extension Disconnected: ${extDiag?.diagnosis || 'Waiting for connection'}. Please enable in chrome://extensions`
              }
            >
              <span className={`extension-status-dot ${extDiag?.connected ? 'online' : 'offline'}`} />
              <span>
                {extDiag?.connected
                  ? 'Chrome Bridge Ready'
                  : extDiag?.diagnosis === 'heartbeat_expired'
                  ? 'Bridge Heartbeat Stale'
                  : extDiag?.diagnosis === 'registration_failed'
                  ? 'Bridge Handshake Pending'
                  : 'Chrome Extension Disconnected'}
              </span>
            </span>
          </div>
        </header>

        {/* Dashboard */}
        {activeTab === 'dashboard' && (
          <div className="dashboard-grid">
            {/* Voice Assistant Orb */}
            <div className="orb-section">
              <div
                className={`orb-wrapper ${status}`}
                title="Voice assistant status"
              >
                <div className="dot-ring">
                  {Array.from({ length: 7 }).map((_, index) => (
                    <span
                      key={index}
                      className={`pulse-dot dot-${index}`}
                    />
                  ))}
                </div>

                <div className="assistant-orb">
                  <div className="orb-core">
                    {status === 'listening' ? (
                      <span className="mic-symbol">🎤</span>
                    ) : (
                      <span>VA</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Actual backend voice status */}
              <div
                className="voice-state-container"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  gap: '12px',
                }}
              >
                <div
                  className={`handsfree-status-badge ${status}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    padding: '10px 22px',
                    borderRadius: '24px',
                    background:
                      status === 'listening'
                        ? 'rgba(59, 130, 246, 0.2)'
                        : status === 'processing'
                          ? 'rgba(234, 179, 8, 0.2)'
                          : status === 'searching'
                            ? 'rgba(14, 165, 233, 0.2)'
                            : status === 'speaking'
                              ? 'rgba(168, 85, 247, 0.2)'
                              : status === 'paused'
                                ? 'rgba(239, 68, 68, 0.15)'
                                : 'rgba(34, 197, 94, 0.15)',
                    border:
                      status === 'listening'
                        ? '1px solid rgba(59, 130, 246, 0.5)'
                        : status === 'processing'
                          ? '1px solid rgba(234, 179, 8, 0.5)'
                          : status === 'searching'
                            ? '1px solid rgba(14, 165, 233, 0.5)'
                            : status === 'speaking'
                              ? '1px solid rgba(168, 85, 247, 0.5)'
                              : status === 'paused'
                                ? '1px solid rgba(239, 68, 68, 0.4)'
                                : '1px solid rgba(34, 197, 94, 0.4)',
                    color: '#f8fafc',
                    fontSize: '14px',
                    fontWeight: 500,
                    letterSpacing: '0.2px',
                    boxShadow:
                      status === 'listening'
                        ? '0 0 16px rgba(59, 130, 246, 0.35)'
                        : 'none',
                    transition: 'all 0.3s ease',
                  }}
                >
                  <span
                    className={`status-indicator-dot ${status}`}
                    style={{
                      width: '10px',
                      height: '10px',
                      borderRadius: '50%',
                      background:
                        status === 'listening'
                          ? '#3b82f6'
                          : status === 'processing'
                            ? '#eab308'
                            : status === 'searching'
                              ? '#0ea5e9'
                              : status === 'speaking'
                                ? '#a855f7'
                                : status === 'paused'
                                  ? '#ef4444'
                                  : '#22c55e',
                      boxShadow: '0 0 8px currentColor',
                    }}
                  />

                  <span>
                    {status === 'starting' &&
                      '⏳ Initializing Audio & Model...'}
                    {status === 'listening' &&
                      '⚡ Listening for command...'}
                    {status === 'processing' &&
                      '⚙️ Executing command...'}
                    {status === 'searching' &&
                      '🔍 Finding reliable information...'}
                    {status === 'speaking' &&
                      '🔊 Speaking response...'}
                    {status === 'waiting' &&
                      '🎙️ Listening for "Hey Maya"...'}
                    {status === 'idle' &&
                      '🎙️ Voice Assistant Active'}
                    {status === 'paused' &&
                      '⏸️ Assistant Paused'}
                    {status === 'error' &&
                      '⚠️ Voice Assistant Error'}
                    {status === 'wake_detected' &&
                      '⚡ "Hey Maya" Detected!'}
                    {status === 'recording_command' &&
                      '🎙️ Recording instruction...'}
                    {status === 'transcribing' &&
                      '📝 Transcribing speech...'}
                    {status === 'understanding_intent' &&
                      '🧠 Understanding intent...'}
                    {status === 'resolving_context' &&
                      '🔗 Resolving context...'}
                    {status === 'planning_multi_step' &&
                      '📋 Planning multi-step tasks...'}
                    {status === 'executing_task' &&
                      '⚙️ Executing task...'}
                    {status === 'awaiting_confirmation' &&
                      '❓ Awaiting your confirmation...'}
                    {status === 'awaiting_clarification' &&
                      '🔍 Clarification needed...'}
                    {status === 'generating_response' &&
                      '✨ Formulating response...'}
                  </span>
                </div>

                {/* Optional pause/resume controls */}
                <div
                  style={{
                    display: 'flex',
                    gap: '8px',
                    alignItems: 'center',
                  }}
                >
                  {status !== 'paused' ? (
                    <button
                      type="button"
                      className="quick-action-pill"
                      style={{
                        padding: '6px 16px',
                        fontSize: '13px',
                      }}
                      onClick={() => void handlePause()}
                      title="Pause voice listening"
                    >
                      ⏸ Pause Listening
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="quick-action-pill"
                      style={{
                        padding: '6px 16px',
                        fontSize: '13px',
                        borderColor: 'var(--accent-green)',
                        color: 'var(--accent-green)',
                      }}
                      onClick={() => void handleResume()}
                      title="Resume voice listening"
                    >
                      ▶ Resume Listening
                    </button>
                  )}
                </div>
              </div>

              <div className="orb-caption">
                <h3>Voice-Controlled Assistant</h3>

                {transcript ? (
                  <p className="live-transcript">
                    "{transcript}"
                  </p>
                ) : (
                  <p>
                    Automatic hands-free operation · English & Nepali TTS ·
                    Wake Word: <strong>"Hey Maya"</strong>
                  </p>
                )}
              </div>
            </div>

            {/* Live Conversation */}
            <div className="conversation-panel">
              <div className="conversation-header">
                <h3>Live Interaction</h3>
                <span className="msg-count">
                  {messages.length} messages
                </span>
              </div>

              <div className="messages-stream">
                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={`message-bubble ${message.sender}`}
                  >
                    <div className="bubble-content">
                      <div className="sender-tag">
                        {message.sender === 'user'
                          ? 'You'
                          : message.sender === 'assistant'
                            ? 'VA Assist'
                            : 'System'}
                      </div>

                      <p>{message.text}</p>

                      {message.openedPage && (
                        <div
                          className="opened-page-banner"
                          style={{
                            marginTop: '10px',
                            padding: '10px 14px',
                            background: 'rgba(59, 130, 246, 0.12)',
                            border: '1px solid rgba(59, 130, 246, 0.35)',
                            borderRadius: '8px',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            textAlign: 'left',
                          }}
                        >
                          <span style={{ fontSize: '20px' }}>🌐</span>
                          <div>
                            <div style={{ fontWeight: 600, fontSize: '13px', color: '#60a5fa' }}>
                              Active Webpage: {message.openedPage.title}
                            </div>
                            <div style={{ fontSize: '11px', color: 'rgba(255, 255, 255, 0.65)', wordBreak: 'break-all' }}>
                              {message.openedPage.url}
                            </div>
                          </div>
                        </div>
                      )}

                      {message.headlines && message.headlines.length > 0 && (
                        <div
                          className="headlines-container"
                          style={{
                            marginTop: '12px',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '8px',
                          }}
                        >
                          <div
                            style={{
                              fontSize: '12px',
                              fontWeight: 700,
                              color: '#f59e0b',
                              textTransform: 'uppercase',
                              letterSpacing: '0.5px',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '6px',
                            }}
                          >
                            <span>📰</span> Top Headlines
                          </div>
                          {message.headlines.map((item) => (
                            <div
                              key={item.number}
                              className="headline-card"
                              style={{
                                background: 'rgba(255, 255, 255, 0.05)',
                                border: '1px solid rgba(245, 158, 11, 0.3)',
                                borderRadius: '8px',
                                padding: '10px 12px',
                                display: 'flex',
                                gap: '10px',
                                alignItems: 'flex-start',
                                textAlign: 'left',
                              }}
                            >
                              <span
                                style={{
                                  background: '#f59e0b',
                                  color: '#000000',
                                  fontWeight: 700,
                                  fontSize: '11px',
                                  borderRadius: '50%',
                                  minWidth: '20px',
                                  height: '20px',
                                  display: 'inline-flex',
                                  alignItems: 'center',
                                  justifyContent: 'center',
                                  marginTop: '2px',
                                }}
                              >
                                {item.number}
                              </span>
                              <div style={{ flex: 1, minWidth: 0 }}>
                                <div style={{ color: '#ffffff', fontWeight: 600, fontSize: '13px', lineHeight: 1.4 }}>
                                  {item.title}
                                </div>
                                {item.snippet && (
                                  <div style={{ color: 'rgba(255, 255, 255, 0.65)', fontSize: '12px', marginTop: '4px', lineHeight: 1.3 }}>
                                    {item.snippet}
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      {message.searchResults && message.searchResults.length > 0 && (
                        <div
                          className="search-results-container"
                          style={{
                            marginTop: '12px',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '8px',
                          }}
                        >
                          {message.searchResults.map((item) => (
                            <div
                              key={item.number}
                              className="search-result-card"
                              style={{
                                background: 'rgba(255, 255, 255, 0.05)',
                                border: item.is_official
                                  ? '1px solid rgba(34, 197, 94, 0.4)'
                                  : '1px solid rgba(255, 255, 255, 0.12)',
                                borderRadius: '8px',
                                padding: '10px 12px',
                                display: 'flex',
                                flexDirection: 'column',
                                gap: '4px',
                                textAlign: 'left',
                              }}
                            >
                              <div
                                style={{
                                  display: 'flex',
                                  alignItems: 'center',
                                  justifyContent: 'space-between',
                                  gap: '8px',
                                  flexWrap: 'wrap',
                                }}
                              >
                                <div
                                  style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: '8px',
                                    flex: 1,
                                    minWidth: 0,
                                  }}
                                >
                                  <span
                                    style={{
                                      background: item.is_official ? '#16a34a' : '#2563eb',
                                      color: '#ffffff',
                                      fontWeight: 700,
                                      fontSize: '11px',
                                      borderRadius: '50%',
                                      minWidth: '20px',
                                      height: '20px',
                                      display: 'inline-flex',
                                      alignItems: 'center',
                                      justifyContent: 'center',
                                    }}
                                  >
                                    {item.number}
                                  </span>
                                  <a
                                    href={item.url}
                                    onClick={(e) => {
                                      e.preventDefault();
                                      void handleSendCommand(`Open result ${item.number}`);
                                    }}
                                    style={{
                                      color: '#60a5fa',
                                      fontWeight: 600,
                                      fontSize: '13px',
                                      textDecoration: 'none',
                                      overflow: 'hidden',
                                      textOverflow: 'ellipsis',
                                      whiteSpace: 'nowrap',
                                      cursor: 'pointer',
                                    }}
                                    title={`Click to open ${item.title} in existing Chrome`}
                                  >
                                    {item.title}
                                  </a>
                                </div>
                                {item.is_official && (
                                  <span
                                    style={{
                                      background: 'rgba(34, 197, 94, 0.15)',
                                      color: '#4ade80',
                                      border: '1px solid rgba(34, 197, 94, 0.35)',
                                      fontSize: '11px',
                                      fontWeight: 600,
                                      padding: '2px 8px',
                                      borderRadius: '12px',
                                      whiteSpace: 'nowrap',
                                    }}
                                  >
                                    ✓ Official
                                  </span>
                                )}
                              </div>

                              <div style={{ fontSize: '11px', color: '#94a3b8', paddingLeft: '28px', display: 'flex', flexDirection: 'column', gap: '2px' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                  {item.publisher && (
                                    <span style={{ color: '#e2e8f0', fontWeight: 600 }}>{item.publisher}</span>
                                  )}
                                  {item.publisher && <span>•</span>}
                                  <span>{item.domain}</span>
                                </div>
                                <span style={{ color: '#64748b', fontSize: '10px', wordBreak: 'break-all' }}>{item.url}</span>
                              </div>

                              {item.snippet && (
                                <p
                                  style={{
                                    margin: '4px 0 0',
                                    paddingLeft: '28px',
                                    fontSize: '12px',
                                    color: '#cbd5e1',
                                    lineHeight: '1.4',
                                  }}
                                >
                                  {item.snippet}
                                </p>
                              )}

                              <div style={{ marginTop: '4px', paddingLeft: '28px' }}>
                                <button
                                  type="button"
                                  onClick={() => void handleSendCommand(`Open result ${item.number}`)}
                                  className="quick-action-pill"
                                  style={{
                                    padding: '3px 10px',
                                    fontSize: '11px',
                                    borderRadius: '6px',
                                  }}
                                >
                                  Open result {item.number}
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      <span className="timestamp">
                        {message.timestamp}
                      </span>
                    </div>
                  </div>
                ))}

                {(status === 'processing' || status === 'searching') && (
                  <div className="message-bubble assistant typing">
                    <div className="typing-dots">
                      <span />
                      <span />
                      <span />
                    </div>
                  </div>
                )}

                <div ref={messagesEndRef} />
              </div>

              {/* Optional typed-command backup */}
              <form
                className="command-input-form"
                onSubmit={handleFormSubmit}
              >
                <input
                  type="text"
                  placeholder="Type a command or ask a question (e.g. What is machine learning?, Open YouTube)..."
                  value={typedCommand}
                  onChange={(e) => setTypedCommand(e.target.value)}
                  disabled={status === 'processing' || status === 'searching'}
                />

                <button
                  type="submit"
                  disabled={
                    !typedCommand.trim() || status === 'processing' || status === 'searching'
                  }
                >
                  Send
                </button>
              </form>
            </div>
          </div>
        )}

        {/* History Tab */}
        {activeTab === 'history' && (
          <div className="history-tab">
            <div className="history-header">
              <h3>Stored Conversation History (MongoDB)</h3>

              <input
                type="text"
                placeholder="Search past conversations..."
                value={historySearch}
                onChange={(e) => setHistorySearch(e.target.value)}
                className="search-input"
              />
            </div>

            {historyLoading ? (
              <p className="loading-text">
                Loading conversations...
              </p>
            ) : filteredHistory.length === 0 ? (
              <p className="empty-text">
                No conversation records found.
              </p>
            ) : (
              <div className="history-list">
                {filteredHistory.map((item) => (
                  <div
                    key={item.id}
                    className="history-card"
                    onClick={() => void handleSelectConversation(item.id)}
                  >
                    <div className="history-top">
                      <strong>
                        {item.title || item.userCommand}
                      </strong>

                      <span className="history-time">
                        {new Date(
                          item.createdAt,
                        ).toLocaleDateString()}{' '}
                        ·{' '}
                        {new Date(
                          item.createdAt,
                        ).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    </div>

                    <p className="history-reply">
                      {item.messages && item.messages.length > 0
                        ? `${item.messages.length} messages · ${item.messages[item.messages.length - 1].sender === 'user' ? 'You' : 'VA Assist'}: ${item.messages[item.messages.length - 1].text}`
                        : `VA Assist: ${item.assistantResponse}`}
                    </p>
                  </div>
                ))}

                {hasMore && (
                  <div
                    style={{
                      textAlign: 'center',
                      marginTop: '16px',
                    }}
                  >
                    <button
                      className="quick-action-pill"
                      onClick={() => void loadHistory(true)}
                      disabled={historyLoading}
                    >
                      {historyLoading
                        ? 'Loading more...'
                        : 'Load More Conversations'}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Features & Help */}
        {activeTab === 'features' && (
          <div className="features-tab">
            <h3>Supported Voice Commands</h3>

            <div className="features-grid">
              <div className="feature-box">
                <h4>🌐 Universal Web Search</h4>
                <p>"Search for PCPS College"</p>
                <p>"Open the first result"</p>
                <p>"Click result number two"</p>
              </div>

              <div className="feature-box">
                <h4>📰 News & Headlines</h4>
                <p>"Search Kantipur News"</p>
                <p>"Read the top headlines"</p>
                <p>"Read the first headline"</p>
              </div>

              <div className="feature-box">
                <h4>▶ Dedicated YouTube</h4>
                <p>• Play video</p>
                <p>• Pause video</p>
                <p>• Stop video</p>
                <p>• Search videos</p>
                <p>• Next video</p>
              </div>

              <div className="feature-box">
                <h4>📘 Facebook</h4>
                <p>• Play video</p>
                <p>• Pause video</p>
                <p>• Stop video</p>
                <p>• Search videos</p>
                <p>• Next video</p>
              </div>

              <div className="feature-box">
                <h4>📸 Instagram</h4>
                <p>• Play video</p>
                <p>• Pause video</p>
                <p>• Stop video</p>
                <p>• Search videos</p>
                <p>• Next video</p>
              </div>

              <div className="feature-box">
                <h4>🎵 TikTok</h4>
                <p>• Play video</p>
                <p>• Pause video</p>
                <p>• Stop video</p>
                <p>• Search videos</p>
                <p>• Next video</p>
              </div>

              <div className="feature-box">
                <h4>📝 Microsoft Word</h4>
                <p>"Open Word and type my assignment"</p>
                <p>"Make it bold" · "Save document"</p>
                <p>"Read document content aloud"</p>
              </div>

              <div className="feature-box">
                <h4>📊 Microsoft Excel</h4>
                <p>"Open Excel" · "Set cell A1 to 500"</p>
                <p>"Insert sum formula in B5"</p>
                <p>"Read cell A1" · "Save spreadsheet"</p>
              </div>

              <div className="feature-box">
                <h4>💬 Bilingual Natural Conversation</h4>
                <p>
                  Speak naturally in Nepali or English, and VA Assist
                  understands and responds conversationally in both languages.
                </p>
                <p>• Natural conversation in English</p>
                <p>• Natural conversation in Nepali</p>
                <p>• Understand and respond in both languages</p>
                <p>• Conversational voice interaction</p>
                <p>• Natural voice responses</p>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
