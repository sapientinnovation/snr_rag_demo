
import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Bot,
  MessageSquare,
  Plus,
  Send,
  PanelLeftClose,
  PanelLeftOpen,
  Sparkles,
  User,
  Loader2,
  AlertCircle,
  Trash2,
} from 'lucide-react'
import './App.css'

const API_BASE = 'http://127.0.0.1:8000/api/v1'

interface Conversation {
  id: string
  title: string
  created_at: string
  updated_at: string
}

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at?: string
}

interface ChatResponse {
  response: string
  model: string
  conversation_id: string
}

function App() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [messages, setMessages] = useState<Message[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [error, setError] = useState('')
  const [model, setModel] = useState('Gemini')

  const [deletingConversationId, setDeletingConversationId] =
    useState<string | null>(null)

  const [conversationToDelete, setConversationToDelete] =
    useState<Conversation | null>(null)

  const messagesEndRef = useRef<HTMLDivElement>(null)

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages, loading])

  // Load all conversations
  const loadConversations = async () => {
    try {
      const response = await axios.get(`${API_BASE}/conversations/`)
      setConversations(response.data)
    } catch (err) {
      console.error('Could not load conversations:', err)
    }
  }

  useEffect(() => {
    void loadConversations()
  }, [])

  // Start a new chat
  const startNewChat = () => {
    setActiveConversationId(null)
    setMessages([])
    setInput('')
    setError('')
  }

  // Open previous conversation
  const openConversation = async (id: string) => {
    try {
      setLoadingHistory(true)
      setError('')
      setActiveConversationId(id)
      setMessages([])

      const response = await axios.get(`${API_BASE}/conversations/${id}`)

      if (activeConversationId === id || true) {
        setMessages(response.data.messages || [])
      }
    } catch (err) {
      console.error('Could not load conversation:', err)
      setError('Could not load this conversation. Please try again.')
    } finally {
      setLoadingHistory(false)
    }
  }

  // Open custom delete confirmation
  const requestDeleteConversation = (conversation: Conversation) => {
    setConversationToDelete(conversation)
  }

  // Delete conversation from backend
  const deleteConversation = async () => {
    if (!conversationToDelete || deletingConversationId) return

    const id = conversationToDelete.id

    try {
      setDeletingConversationId(id)
      setError('')

      await axios.delete(`${API_BASE}/conversations/${id}`)

      setConversations((previous) =>
        previous.filter((conversation) => conversation.id !== id)
      )

      if (activeConversationId === id) {
        setActiveConversationId(null)
        setMessages([])
        setInput('')
      }

      setConversationToDelete(null)
    } catch (err) {
      console.error('Could not delete conversation:', err)
      setError('Could not delete this conversation. Please try again.')
    } finally {
      setDeletingConversationId(null)
    }
  }

  // Send message to Gemini
  const sendMessage = async () => {
    const messageText = input.trim()

    if (!messageText || loading) return

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: messageText,
    }

    setMessages((previous) => [...previous, userMessage])
    setInput('')
    setLoading(true)
    setError('')

    try {
      const payload: {
        message: string
        conversation_id?: string
      } = {
        message: messageText,
      }

      if (activeConversationId) {
        payload.conversation_id = activeConversationId
      }

      const response = await axios.post<ChatResponse>(
        `${API_BASE}/chat/`,
        payload
      )

      const assistantMessage: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: response.data.response,
      }

      setMessages((previous) => [...previous, assistantMessage])
      setActiveConversationId(response.data.conversation_id)
      setModel(response.data.model || 'Gemini')

      await loadConversations()
    } catch (err) {
      console.error('Chat request failed:', err)
      setError(
        'Unable to connect to the AI service. Check that your backend is running and try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  // Format conversation date
  const formatDate = (date: string) => {
    const value = new Date(date)

    return value.toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
    })
  }

  return (
    <div className="app-shell">

      {/* PREMIUM DELETE CONFIRMATION MODAL */}
      {conversationToDelete && (
        <div
          className="delete-modal-overlay"
          onClick={() => {
            if (!deletingConversationId) {
              setConversationToDelete(null)
            }
          }}
        >
          <div
            className="delete-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-modal-title"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="delete-modal-icon">
              <Trash2 size={26} />
            </div>

            <div className="delete-modal-content">
              <span className="delete-modal-label">
                CONFIRM DELETION
              </span>

              <h2 id="delete-modal-title">
                Delete conversation?
              </h2>

              <p>
                Are you sure you want to delete{' '}
                <strong>
                  "{conversationToDelete.title || 'New Chat'}"
                </strong>
                ?
              </p>

              <p className="delete-modal-warning">
                This conversation and all its messages will be permanently
                deleted. This action cannot be undone.
              </p>
            </div>

            <div className="delete-modal-actions">
              <button
                className="delete-cancel-button"
                onClick={() => setConversationToDelete(null)}
                disabled={deletingConversationId !== null}
              >
                Cancel
              </button>

              <button
                className="delete-confirm-button"
                onClick={() => void deleteConversation()}
                disabled={deletingConversationId !== null}
              >
                {deletingConversationId ? (
                  <>
                    <Loader2 className="spin" size={17} />
                    Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 size={17} />
                    Delete conversation
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SIDEBAR */}
      {sidebarOpen && (
        <aside className="sidebar">
          <div className="brand">
            <div className="brand-icon">
              <Sparkles size={22} />
            </div>

            <div className="brand-name">
              <span>SAPIENT</span>
              <small>AI INTELLIGENCE</small>
            </div>

            <button
              className="icon-button sidebar-toggle"
              onClick={() => setSidebarOpen(false)}
              title="Close sidebar"
            >
              <PanelLeftClose size={19} />
            </button>
          </div>

          <button className="new-chat-button" onClick={startNewChat}>
            <Plus size={19} />
            <span>New conversation</span>
          </button>

          <div className="history-heading">
            YOUR CONVERSATIONS
          </div>

          <div className="conversation-list">
            {conversations.map((conversation) => (
              <div
                key={conversation.id}
                className="conversation-item-wrapper"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  width: '100%',
                }}
              >
                <button
                  className={`conversation-item ${
                    activeConversationId === conversation.id ? 'active' : ''
                  }`}
                  style={{ flex: 1, minWidth: 0 }}
                  onClick={() => void openConversation(conversation.id)}
                  disabled={deletingConversationId === conversation.id}
                >
                  <MessageSquare size={16} />

                  <span className="conversation-title">
                    {conversation.title || 'New Chat'}
                  </span>

                  <small>
                    {formatDate(conversation.updated_at)}
                  </small>
                </button>

                <button
                  className="icon-button conversation-delete-button"
                  style={{
                    flexShrink: 0,
                    opacity:
                      deletingConversationId === conversation.id ? 0.5 : 1,
                  }}
                  onClick={() =>
                    requestDeleteConversation(conversation)
                  }
                  disabled={deletingConversationId === conversation.id}
                  title="Delete conversation"
                  aria-label={`Delete ${conversation.title || 'conversation'}`}
                >
                  {deletingConversationId === conversation.id ? (
                    <Loader2 className="spin" size={16} />
                  ) : (
                    <Trash2 size={16} />
                  )}
                </button>
              </div>
            ))}

            {conversations.length === 0 && (
              <p className="empty-history">
                Your conversations will appear here.
              </p>
            )}
          </div>

          <div className="sidebar-footer">
            <div className="profile-avatar">S</div>

            <div className="profile-details">
              <strong>SAPIENT User</strong>
              <span>Personal workspace</span>
            </div>

            <Bot size={19} className="footer-bot" />
          </div>
        </aside>
      )}

      {/* MAIN PANEL */}
      <main className="main-panel">
        <header className="topbar">
          <div className="topbar-left">
            {!sidebarOpen && (
              <button
                className="icon-button"
                onClick={() => setSidebarOpen(true)}
                title="Open sidebar"
              >
                <PanelLeftOpen size={20} />
              </button>
            )}

            <div className="page-heading">
              <span>AI Workspace</span>
              <small>
                Intelligence that moves you forward
              </small>
            </div>
          </div>

          <div className="model-selector">
            <span className="status-dot" />
            {model}
          </div>
        </header>

        {/* CHAT AREA */}
        <section className="chat-area">
          {messages.length === 0 && !loadingHistory ? (
            <div className="welcome-screen">
              <div className="welcome-icon">
                <Sparkles size={30} />
              </div>

              <div className="welcome-label">
                WELCOME TO SAPIENT
              </div>

              <h1>
                Think smarter.
                <br />
                <span>Build beyond.</span>
              </h1>

              <p className="welcome-description">
                Your intelligent AI assistant is ready. Ask questions,
                explore ideas, write code, and solve complex problems.
              </p>

              <div className="suggestion-grid">
                <button
                  onClick={() =>
                    setInput(
                      'Explain artificial intelligence in simple words.'
                    )
                  }
                >
                  <span className="suggestion-icon blue">
                    <Bot size={18} />
                  </span>
                  <strong>Learn something</strong>
                  <small>Explain a complex topic simply</small>
                </button>

                <button
                  onClick={() =>
                    setInput('Help me build a React application.')
                  }
                >
                  <span className="suggestion-icon purple">
                    <MessageSquare size={18} />
                  </span>
                  <strong>Build an application</strong>
                  <small>Get help with software development</small>
                </button>

                <button
                  onClick={() =>
                    setInput('Give me ideas for growing a business.')
                  }
                >
                  <span className="suggestion-icon cyan">
                    <Sparkles size={18} />
                  </span>
                  <strong>Explore ideas</strong>
                  <small>Brainstorm and create new plans</small>
                </button>
              </div>
            </div>
          ) : (
            <div className="messages-container">
              {loadingHistory && (
                <div className="history-loading">
                  <Loader2 className="spin" size={20} />
                  Loading conversation...
                </div>
              )}

              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`message-row ${message.role}`}
                >
                  <div className={`message-avatar ${message.role}`}>
                    {message.role === 'assistant' ? (
                      <Sparkles size={18} />
                    ) : (
                      <User size={18} />
                    )}
                  </div>

                  <div className="message-content">
                    <div className="message-author">
                      {message.role === 'assistant'
                        ? 'SAPIENT AI'
                        : 'YOU'}
                    </div>

                    <div className="markdown-content">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {message.content}
                      </ReactMarkdown>
                    </div>
                  </div>
                </div>
              ))}

              {loading && (
                <div className="message-row assistant">
                  <div className="message-avatar assistant">
                    <Sparkles size={18} />
                  </div>

                  <div className="message-content">
                    <div className="message-author">
                      SAPIENT AI
                    </div>

                    <div className="typing-indicator">
                      <span />
                      <span />
                      <span />
                    </div>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
        </section>

        {/* MESSAGE COMPOSER */}
        <footer className="composer-area">
          {error && (
            <div className="error-message">
              <AlertCircle size={17} />
              {error}
            </div>
          )}

          <form
            className="composer"
            onSubmit={(event) => {
              event.preventDefault()
              void sendMessage()
            }}
          >
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  void sendMessage()
                }
              }}
              placeholder="Message SAPIENT AI..."
              rows={1}
              disabled={loading}
            />

            <button
              className="send-button"
              type="submit"
              disabled={!input.trim() || loading}
              title="Send message"
            >
              {loading ? (
                <Loader2 className="spin" size={19} />
              ) : (
                <Send size={19} />
              )}
            </button>
          </form>

          <p className="disclaimer">
            SAPIENT AI can make mistakes. Verify important information.
          </p>
        </footer>
      </main>
    </div>
  )
}

export default App
