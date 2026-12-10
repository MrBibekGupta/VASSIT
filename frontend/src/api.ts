/**
 * VAssist Frontend API Client
 * ---------------------------
 * Configures the Axios HTTP client and WebSocket URL used by the React UI
 * to communicate with the local FastAPI backend (http://127.0.0.1:8000).
 */
import axios from 'axios'

// Base URL for REST API endpoints (health, conversations, voice control, commands)
const API_BASE_URL = 'http://127.0.0.1:8000/api'
// WebSocket endpoint for real-time voice state and conversation updates
export const WS_URL = 'ws://127.0.0.1:8000/api/ws'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
})

export interface MessageItem {
  id: string
  sender: 'user' | 'assistant' | 'system'
  text: string
  timestamp: string
  extra?: Record<string, any>
}

export interface Conversation {
  id: string
  conversationId?: string
  title: string
  userCommand: string
  assistantResponse: string
  language: 'en' | 'ne'
  messages?: MessageItem[]
  messageCount?: number
  createdAt: string
  updatedAt: string
}

export interface SearchResultItem {
  number: number
  title: string
  publisher?: string
  domain: string
  snippet: string
  url: string
  is_official: boolean
}

export interface SocialPlatformStateData {
  activePlatform?: string
  canonicalHost?: string
  currentUrl?: string
  pageType?: string
  searchQuery?: string
  videoUrl?: string
  playbackState?: 'playing' | 'paused' | 'stopped' | 'unknown'
  audioState?: 'muted' | 'unmuted' | 'unknown'
  volumeLevel?: number
  likeState?: 'liked' | 'unliked' | 'unknown'
  videoTitle?: string
}

export interface CommandResult {
  success: boolean
  handled: boolean
  command: string
  response: string
  searchResults?: SearchResultItem[]
  headlines?: any[]
  openedPage?: any
  clearSearchResults?: boolean
  activeSocialPlatform?: string
  socialState?: SocialPlatformStateData
}

interface ApiResponse<T> {
  success: boolean
  message?: string
  count?: number
  total?: number
  data: T
}

// Send typed or voice command to the universal Python backend
export async function sendCommand(command: string): Promise<CommandResult> {
  try {
    const response = await api.post<CommandResult>('/command', { command })
    return response.data
  } catch (error) {
    console.error('Failed to execute command via backend API:', error)
    throw error
  }
}

// Save a conversation to MongoDB through the Python backend
export async function saveConversation(
  userCommand: string,
  assistantResponse: string,
  language: 'en' | 'ne' = 'en',
): Promise<Conversation> {
  try {
    const response = await api.post<ApiResponse<Conversation>>(
      '/conversations',
      {
        userCommand,
        assistantResponse,
        language,
      },
    )
    return response.data.data
  } catch (error) {
    console.error('Failed to save conversation:', error)
    throw error
  }
}

// Fetch conversation history from MongoDB
export async function getConversations(skip: number = 0, limit: number = 100): Promise<Conversation[]> {
  try {
    const response = await api.get<ApiResponse<Conversation[]>>('/conversations', {
      params: { skip, limit },
    })
    if (!Array.isArray(response.data.data)) {
      console.error('Unexpected conversation API response:', response.data)
      return []
    }
    return response.data.data
  } catch (error) {
    console.error('Failed to fetch conversations:', error)
    throw error
  }
}

// Start a fresh conversation session
export async function startNewConversationApi(): Promise<{ success: boolean; message: string }> {
  try {
    const response = await api.post<{ success: boolean; message: string }>('/conversations/new')
    return response.data
  } catch (error) {
    console.error('Failed to start new conversation session:', error)
    throw error
  }
}

// Select an active conversation from history
export async function selectConversationApi(conversationId: string): Promise<Conversation> {
  try {
    const response = await api.post<ApiResponse<Conversation>>(`/conversations/${conversationId}/select`)
    return response.data.data
  } catch (error) {
    console.error('Failed to select conversation:', error)
    throw error
  }
}

// Fetch a complete conversation by ID
export async function getConversationByIdApi(conversationId: string): Promise<Conversation> {
  try {
    const response = await api.get<ApiResponse<Conversation>>(`/conversations/${conversationId}`)
    return response.data.data
  } catch (error) {
    console.error('Failed to fetch conversation by id:', error)
    throw error
  }
}

// Voice Assistant Service controls
export interface VoiceEngineStatus {
  success: boolean
  running: boolean
  paused: boolean
  state: string
  greeting_spoken: boolean
  last_command: string
  last_response: string
}

export async function getVoiceStatus(): Promise<VoiceEngineStatus> {
  const response = await api.get<VoiceEngineStatus>('/voice/status')
  return response.data
}

export async function pauseVoice(): Promise<VoiceEngineStatus> {
  const response = await api.post<VoiceEngineStatus>('/voice/pause')
  return response.data
}

export async function resumeVoice(): Promise<VoiceEngineStatus> {
  const response = await api.post<VoiceEngineStatus>('/voice/resume')
  return response.data
}

export async function restartVoice(): Promise<VoiceEngineStatus> {
  const response = await api.post<VoiceEngineStatus>('/voice/restart')
  return response.data
}

export interface ExtensionBridgeDiagnostic {
  connected: boolean
  state_category: string
  diagnosis: string
  status_text: string
  registration: string
  session_id: string
  connection_duration_seconds: number
  last_heartbeat: number
  seconds_since_heartbeat: number | null
  total_commands_executed: number
  last_disconnect_reason: string
  last_connection_error: string
  active_browser_tab: string | null
}

export interface SystemDiagnostic {
  success: boolean
  timestamp: number
  backend: {
    status: string
    uptime_seconds: number
    websocket_route: string
    websocket_registered: boolean
  }
  database: {
    status: string
    connected: boolean
  }
  voice_engine: VoiceEngineStatus
  extension_bridge: ExtensionBridgeDiagnostic
  existing_chrome: {
    running: boolean
    process_count: number
    pids: number[]
    controlled_via: string
  }
}

export interface PreservedTaskInfo {
  service_id: string
  task_name: string
  task_type: string
  state: Record<string, any>
  preserved_at: number
  expires_at: number
}

export interface ActiveServiceState {
  active_service_id: string
  active_service_name: string
  active_service_short_name: string
  active_service_icon: string
  active_service_category: string
  active_service_description: string
  last_switch_time: number
  switch_reason: string
  preserved_tasks: Record<string, PreservedTaskInfo>
}

export async function getActiveService(): Promise<ActiveServiceState> {
  const response = await api.get<{ success: boolean } & ActiveServiceState>('/service/active')
  return response.data
}

export async function switchService(serviceId: string, reason?: string): Promise<ActiveServiceState> {
  const response = await api.post<{ success: boolean } & ActiveServiceState>('/service/switch', {
    service_id: serviceId,
    reason,
  })
  return response.data
}

export async function getDiagnostic(): Promise<SystemDiagnostic> {
  const response = await api.get<SystemDiagnostic>('/diagnostic')
  return response.data
}

export default api
