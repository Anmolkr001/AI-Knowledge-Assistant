import { useCallback, useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Plus,
  Send,
  Sparkles,
  BookOpen,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Copy,
  Check,
  Filter,
  Trash2,
  Pencil,
  X,
  Loader2,
  GitBranch,
  Flag,
} from 'lucide-react';
import { flagMessageForReview } from '../services/adminService';
import { askQuestion } from '../services/chatService';
import {
  createConversation,
  deleteConversation,
  getConversationDetail,
  listConversations,
  renameConversation,
} from '../services/conversationService';
import { listDocuments } from '../services/documentService';
import styles from './ChatPage.module.css';

function ChatPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [activeConvTitle, setActiveConvTitle] = useState('New Conversation');
  const [messages, setMessages] = useState([]);

  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState('');
  const [subjectFilter, setSubjectFilter] = useState('');

  const [question, setQuestion] = useState('');
  const [loadingThread, setLoadingThread] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [copiedId, setCopiedId] = useState(null);
  const [flaggedIds, setFlaggedIds] = useState({});
  const [activeExcerpt, setActiveExcerpt] = useState(null);

  const [renamingId, setRenamingId] = useState(null);
  const [renameText, setRenameText] = useState('');

  const messagesEndRef = useRef(null);

  const loadConversationsList = useCallback(async () => {
    try {
      const list = await listConversations();
      setConversations(list);
    } catch {
      // Non-blocking on initial render
    }
  }, []);

  useEffect(() => {
    loadConversationsList();
    listDocuments()
      .then((rows) =>
        setDocuments(rows.filter((d) => d.status === 'completed' && d.chunk_count > 0))
      )
      .catch(() => {});
  }, [loadConversationsList]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  async function selectConversation(convId) {
    setError('');
    setActiveExcerpt(null);
    setLoadingThread(true);
    try {
      const detail = await getConversationDetail(convId);
      setActiveConvId(detail.id);
      setActiveConvTitle(detail.title);
      setMessages(detail.messages || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingThread(false);
    }
  }

  async function handleNewConversation() {
    setError('');
    setActiveExcerpt(null);
    try {
      const created = await createConversation('New Conversation');
      setActiveConvId(created.id);
      setActiveConvTitle(created.title);
      setMessages([]);
      await loadConversationsList();
    } catch (err) {
      setError(err.message);
    }
  }

  function startRename(event, conv) {
    event.stopPropagation();
    setRenamingId(conv.id);
    setRenameText(conv.title);
  }

  async function submitRename(event, convId) {
    event.stopPropagation();
    if (!renameText.trim()) {
      setRenamingId(null);
      return;
    }
    try {
      const updated = await renameConversation(convId, renameText.trim());
      if (activeConvId === convId) {
        setActiveConvTitle(updated.title);
      }
      setRenamingId(null);
      await loadConversationsList();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteConversation(event, convId) {
    event.stopPropagation();
    if (!window.confirm('Delete this conversation and its message history?')) {
      return;
    }
    try {
      await deleteConversation(convId);
      if (activeConvId === convId) {
        setActiveConvId(null);
        setActiveConvTitle('New Conversation');
        setMessages([]);
      }
      await loadConversationsList();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSend(event) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || sending) return;

    setError('');
    setQuestion('');
    setActiveExcerpt(null);

    const optimisticUserMsg = {
      id: `temp-user-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);
    setSending(true);

    try {
      const res = await askQuestion({
        question: trimmed,
        conversationId: activeConvId,
        documentIds: selectedDocId ? [Number(selectedDocId)] : null,
        subject: subjectFilter,
      });

      setActiveConvId(res.conversation_id);
      const assistantMsg = {
        id: res.message_id,
        role: 'assistant',
        content: res.answer,
        citations: res.citations,
        is_grounded: res.is_grounded,
        is_follow_up: res.is_follow_up,
        rewritten_question: res.rewritten_question,
        retrieval_stats: res.retrieval_stats,
        escalated_to_review: res.escalated_to_review,
        workflow_trace: res.workflow_trace,
      };
      setMessages((prev) => [...prev, assistantMsg]);

      const refreshed = await listConversations();
      setConversations(refreshed);
      const currentMeta = refreshed.find((c) => c.id === res.conversation_id);
      if (currentMeta) {
        setActiveConvTitle(currentMeta.title);
      }
    } catch (err) {
      setMessages((prev) =>
        prev.filter((msg) => msg.id !== optimisticUserMsg.id)
      );
      setQuestion(trimmed);
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  async function handleCopy(msgId, text) {
    await navigator.clipboard.writeText(text);
    setCopiedId(msgId);
    setTimeout(() => setCopiedId(null), 2000);
  }

  async function handleFlag(msgId) {
    const reason = window.prompt(
      'Why are you flagging this AI response for faculty review?',
      'Needs verification or clearer citation'
    );
    if (!reason || !reason.trim()) return;
    try {
      await flagMessageForReview(msgId, reason.trim());
      setFlaggedIds((prev) => ({ ...prev, [msgId]: true }));
    } catch (err) {
      setError(err.message);
    }
  }

  function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      handleSend(event);
    }
  }

  return (
    <div className="container">
      <div className={styles.chatShell}>
        <aside className={styles.sidebar}>
          <button
            type="button"
            onClick={handleNewConversation}
            className={styles.newChatBtn}
          >
            <Plus size={17} />
            <span>New Conversation</span>
          </button>

          <div className={styles.scopeBox}>
            <span className={styles.scopeLabel}>
              <Filter size={13} />
              <span>Retrieval Scope</span>
            </span>
            <select
              aria-label="Filter by document"
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className={styles.select}
            >
              <option value="">All Documents ({documents.length})</option>
              {documents.map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.title}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={subjectFilter}
              onChange={(e) => setSubjectFilter(e.target.value)}
              placeholder="Optional subject filter..."
              className={styles.input}
            />
          </div>

          <span className={styles.scopeLabel}>Conversation History</span>
          <div className={styles.historyList}>
            {conversations.length === 0 ? (
              <p className={styles.historyEmpty}>
                No saved conversations yet. Ask your first question!
              </p>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.id === activeConvId;
                return (
                  <div
                    key={conv.id}
                    onClick={() => selectConversation(conv.id)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') selectConversation(conv.id);
                    }}
                    className={
                      isActive
                        ? `${styles.convItem} ${styles.convItemActive}`
                        : styles.convItem
                    }
                  >
                    <div className={styles.convTitleWrap}>
                      {renamingId === conv.id ? (
                        <input
                          type="text"
                          value={renameText}
                          onChange={(e) => setRenameText(e.target.value)}
                          onClick={(e) => e.stopPropagation()}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') submitRename(e, conv.id);
                            if (e.key === 'Escape') setRenamingId(null);
                          }}
                          onBlur={(e) => submitRename(e, conv.id)}
                          autoFocus
                          className={styles.renameInput}
                        />
                      ) : (
                        <>
                          <div className={styles.convTitle}>{conv.title}</div>
                          <div className={styles.convMeta}>
                            {conv.message_count} message(s)
                          </div>
                        </>
                      )}
                    </div>

                    <div className={styles.convActions}>
                      <button
                        type="button"
                        onClick={(e) => startRename(e, conv)}
                        className={styles.iconBtn}
                        aria-label="Rename conversation"
                        title="Rename"
                      >
                        <Pencil size={13} />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => handleDeleteConversation(e, conv.id)}
                        className={styles.iconBtn}
                        aria-label="Delete conversation"
                        title="Delete"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </aside>

        <section className={styles.chatPane}>
          <header className={styles.chatHeader}>
            <div>
              <h1 className={styles.chatTitle}>{activeConvTitle}</h1>
              <p className={styles.chatSubtitle}>
                Multi-turn RAG assistant with follow-up rewriting &amp; page citations
              </p>
            </div>
          </header>

          <div className={styles.messagesArea}>
            {loadingThread ? (
              <div className={styles.loadingMsg}>
                <Loader2 size={18} className={styles.spin} />
                <span>Loading conversation history...</span>
              </div>
            ) : messages.length === 0 ? (
              <div className={styles.emptyWelcome}>
                <Sparkles size={28} />
                <h2>Ask Anything From Your Study Notes</h2>
                <p>
                  Start a question below, then ask natural follow-ups like{' '}
                  <em>&ldquo;What are its disadvantages?&rdquo;</em> or{' '}
                  <em>&ldquo;Give an example.&rdquo;</em>
                </p>
              </div>
            ) : (
              messages.map((msg) => {
                if (msg.role === 'user') {
                  return (
                    <div key={msg.id} className={styles.msgRowUser}>
                      <div className={styles.userBubble}>{msg.content}</div>
                    </div>
                  );
                }

                const citations = msg.citations || [];
                const excerptForThisMsg =
                  activeExcerpt?.msgId === msg.id ? activeExcerpt.citation : null;

                return (
                  <div key={msg.id} className={styles.msgRowAssistant}>
                    <article className={styles.assistantCard}>
                      <div className={styles.assistantTopBar}>
                        <div className={styles.badgeGroup}>
                          {msg.is_grounded ? (
                            <span className={styles.badgeGrounded}>
                              <CheckCircle2 size={13} />
                              <span>Grounded</span>
                            </span>
                          ) : (
                            <span className={styles.badgeUngrounded}>
                              <AlertTriangle size={13} />
                              <span>Insufficient Context</span>
                            </span>
                          )}

                          {msg.is_follow_up && (
                            <span className={styles.badgeFollowUp}>
                              <GitBranch size={13} />
                              <span>Follow-up Rewritten</span>
                            </span>
                          )}

                          {msg.retrieval_stats?.rerank_applied && (
                            <span className={styles.badgeFollowUp}>
                              <span>
                                Reranked ({msg.retrieval_stats.accepted_count}/
                                {msg.retrieval_stats.candidate_count})
                              </span>
                            </span>
                          )}

                          {msg.escalated_to_review && (
                            <span className={styles.badgeUngrounded}>
                              <AlertTriangle size={13} />
                              <span>Queued for Faculty Review</span>
                            </span>
                          )}
                        </div>

                        <div className={styles.badgeGroup}>
                          <button
                            type="button"
                            onClick={() => handleFlag(msg.id)}
                            disabled={Boolean(flaggedIds[msg.id])}
                            className={styles.copyBtn}
                            title="Flag response for faculty review"
                          >
                            <Flag size={13} />
                            <span>{flaggedIds[msg.id] ? 'Flagged' : 'Flag'}</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleCopy(msg.id, msg.content)}
                            className={styles.copyBtn}
                          >
                            {copiedId === msg.id ? (
                              <Check size={13} />
                            ) : (
                              <Copy size={13} />
                            )}
                            <span>{copiedId === msg.id ? 'Copied' : 'Copy'}</span>
                          </button>
                        </div>
                      </div>

                      {msg.rewritten_question && (
                        <div className={styles.rewriteHint}>
                          Standalone retrieval query:{' '}
                          <strong>{msg.rewritten_question}</strong>
                        </div>
                      )}

                      {msg.workflow_trace && msg.workflow_trace.length > 0 && (
                        <div className={styles.traceHint}>
                          LangGraph path: {msg.workflow_trace.join(' → ')}
                        </div>
                      )}

                      <div className={styles.markdownBody}>
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {msg.content}
                        </ReactMarkdown>
                      </div>

                      {citations.length > 0 && (
                        <div className={styles.citationsWrap}>
                          <div className={styles.citationsLabel}>
                            <BookOpen size={14} />
                            <span>Sources (click to inspect excerpt)</span>
                          </div>
                          <div className={styles.citationPills}>
                            {citations.map((cit) => {
                              const isSelected =
                                excerptForThisMsg?.citation_id === cit.citation_id;
                              return (
                                <button
                                  key={cit.citation_id}
                                  type="button"
                                  onClick={() =>
                                    setActiveExcerpt(
                                      isSelected
                                        ? null
                                        : { msgId: msg.id, citation: cit }
                                    )
                                  }
                                  className={
                                    isSelected
                                      ? `${styles.citationBtn} ${styles.citationBtnActive}`
                                      : styles.citationBtn
                                  }
                                >
                                  <span className={styles.citationIndex}>
                                    Source {cit.source_index}
                                  </span>
                                  <span>{cit.citation_label}</span>
                                </button>
                              );
                            })}
                          </div>

                          {excerptForThisMsg && (
                            <div className={styles.excerptDrawer}>
                              <div className={styles.excerptHeader}>
                                <div>
                                  <strong>{excerptForThisMsg.citation_label}</strong>
                                  <span style={{ color: 'var(--text-secondary)', fontSize: '0.8rem', marginLeft: '8px' }}>
                                    Vector: {(excerptForThisMsg.similarity_score * 100).toFixed(1)}%
                                    {excerptForThisMsg.rerank_score != null
                                      ? ` · Rerank: ${(excerptForThisMsg.rerank_score * 100).toFixed(1)}%`
                                      : ''}
                                  </span>
                                </div>
                                <button
                                  type="button"
                                  onClick={() => setActiveExcerpt(null)}
                                  className={styles.iconBtn}
                                  aria-label="Close excerpt"
                                >
                                  <X size={14} />
                                </button>
                              </div>
                              <p className={styles.excerptText}>
                                {excerptForThisMsg.source_text}
                              </p>
                            </div>
                          )}
                        </div>
                      )}
                    </article>
                  </div>
                );
              })
            )}

            {sending && (
              <div className={styles.loadingMsg}>
                <Loader2 size={18} className={styles.spin} />
                <span>Searching documents and generating grounded answer...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className={styles.composer}>
            {error && (
              <div className={styles.errorBox} role="alert">
                <AlertCircle size={16} />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSend} className={styles.composerForm}>
              <textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask a question or follow-up (Enter to send, Shift+Enter for new line)..."
                className={styles.composerInput}
                rows={1}
              />
              <button
                type="submit"
                disabled={sending || !question.trim()}
                className={styles.sendBtn}
              >
                <Send size={16} />
                <span>Send</span>
              </button>
            </form>
          </div>
        </section>
      </div>
    </div>
  );
}

export default ChatPage;
