import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Users,
  FileText,
  ClipboardCheck,
  CheckCircle2,
  XCircle,
  Edit3,
  AlertCircle,
  Trash2,
  BarChart3,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import {
  fetchAdminOverview,
  fetchEvaluationReport,
  listAdminDocuments,
  listAdminUsers,
  listReviewQueue,
  submitReviewDecision,
  updateAdminDocumentShare,
  updateAdminUser,
} from '../services/adminService';
import { deleteDocument } from '../services/documentService';
import styles from './AdminPage.module.css';

function AdminPage() {
  const { user: currentUser } = useAuth();
  const [activeTab, setActiveTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [reviews, setReviews] = useState([]);
  const [evalReport, setEvalReport] = useState(null);
  const [reviewFilter, setReviewFilter] = useState('pending');

  const [decisionNotes, setDecisionNotes] = useState({});
  const [correctedAnswers, setCorrectedAnswers] = useState({});
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, usr, docs, rev, ev] = await Promise.all([
        fetchAdminOverview(),
        listAdminUsers(),
        listAdminDocuments(),
        listReviewQueue(reviewFilter),
        fetchEvaluationReport(),
      ]);
      setOverview(ov);
      setUsers(usr);
      setDocuments(docs);
      setReviews(rev);
      setEvalReport(ev);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [reviewFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleReviewAction(reviewId, decision) {
    setError('');
    setFeedback('');
    try {
      await submitReviewDecision(reviewId, {
        decision,
        corrected_answer:
          decision === 'corrected' ? correctedAnswers[reviewId] || '' : null,
        notes: decisionNotes[reviewId] || null,
      });
      setFeedback(`Review item #${reviewId} marked as ${decision}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleUserActive(u) {
    setError('');
    setFeedback('');
    try {
      await updateAdminUser(u.id, { is_active: !u.is_active });
      setFeedback(`Updated status for ${u.email}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleChangeRole(u, role) {
    setError('');
    setFeedback('');
    try {
      await updateAdminUser(u.id, { role });
      setFeedback(`Updated role for ${u.email} to ${role}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleToggleShare(doc) {
    setError('');
    setFeedback('');
    try {
      await updateAdminDocumentShare(doc.id, !doc.is_shared);
      setFeedback(`Updated sharing for "${doc.title}".`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteDoc(doc) {
    if (!window.confirm(`Delete "${doc.title}" from MySQL and ChromaDB?`)) {
      return;
    }
    setError('');
    setFeedback('');
    try {
      await deleteDocument(doc.id);
      setFeedback(`Deleted "${doc.title}".`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="container">
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Faculty &amp; Admin Dashboard</h1>
        <p className={styles.subtitle}>
          Monitor system performance, review flagged AI responses, and manage
          users and shared course documents.
        </p>
      </div>

      <div className={styles.tabs} role="tablist">
        <button
          type="button"
          onClick={() => setActiveTab('overview')}
          className={activeTab === 'overview' ? styles.tabBtnActive : styles.tabBtn}
        >
          <Activity size={16} />
          <span>System Overview</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('reviews')}
          className={activeTab === 'reviews' ? styles.tabBtnActive : styles.tabBtn}
        >
          <ClipboardCheck size={16} />
          <span>
            Review Queue ({overview?.pending_reviews ?? reviews.length})
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('users')}
          className={activeTab === 'users' ? styles.tabBtnActive : styles.tabBtn}
        >
          <Users size={16} />
          <span>Users ({users.length})</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('documents')}
          className={activeTab === 'documents' ? styles.tabBtnActive : styles.tabBtn}
        >
          <FileText size={16} />
          <span>Documents ({documents.length})</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('evaluation')}
          className={activeTab === 'evaluation' ? styles.tabBtnActive : styles.tabBtn}
        >
          <BarChart3 size={16} />
          <span>Evaluation Results</span>
        </button>
      </div>

      {error && (
        <div className={styles.alertError} role="alert">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}
      {feedback && (
        <div className={styles.alertSuccess}>
          <CheckCircle2 size={18} />
          <span>{feedback}</span>
        </div>
      )}

      {loading && !overview ? (
        <p className={styles.metaText}>Loading admin metrics...</p>
      ) : (
        <>
          {activeTab === 'overview' && overview && (
            <section className={styles.kpiGrid}>
              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>Total Users</div>
                <div className={styles.kpiValue}>{overview.total_users}</div>
                <div className={styles.kpiSub}>
                  {overview.total_students} students · {overview.total_staff} staff
                </div>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>Documents &amp; Vectors</div>
                <div className={styles.kpiValue}>{overview.total_documents}</div>
                <div className={styles.kpiSub}>
                  {overview.completed_documents} ready · {overview.vector_chunks_indexed}{' '}
                  ChromaDB chunks
                </div>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>Grounded AI Rate</div>
                <div className={styles.kpiValue}>
                  {overview.grounded_rate_percentage}%
                </div>
                <div className={styles.kpiSub}>
                  {overview.grounded_answers} grounded · {overview.ungrounded_answers}{' '}
                  ungrounded
                </div>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>Review &amp; LangGraph</div>
                <div className={styles.kpiValue}>{overview.pending_reviews}</div>
                <div className={styles.kpiSub}>
                  Pending reviews · {overview.total_workflow_runs} runs (
                  {overview.total_workflow_retries} retries)
                </div>
              </article>
            </section>
          )}

          {activeTab === 'reviews' && (
            <section className={styles.card}>
              <div className={styles.rowBetween} style={{ marginBottom: '16px' }}>
                <h2>Human Review Queue &amp; AI Feedback</h2>
                <select
                  value={reviewFilter}
                  onChange={(e) => setReviewFilter(e.target.value)}
                  className={styles.select}
                  style={{ width: '180px' }}
                >
                  <option value="pending">Pending</option>
                  <option value="approved">Approved</option>
                  <option value="corrected">Corrected</option>
                  <option value="rejected">Rejected</option>
                  <option value="">All Statuses</option>
                </select>
              </div>

              {reviews.length === 0 ? (
                <p className={styles.metaText}>
                  No review items match the selected filter.
                </p>
              ) : (
                <div className={styles.list}>
                  {reviews.map((item) => (
                    <article key={item.id} className={styles.reviewItem}>
                      <div className={styles.rowBetween}>
                        <strong>
                          Review #{item.id} · {item.student_email || `User ${item.user_id}`}
                        </strong>
                        <span className={styles.statusBadge}>{item.status}</span>
                      </div>

                      <div className={styles.metaText}>
                        <strong>Reason:</strong> {item.failure_reason}
                      </div>
                      <div>
                        <strong>Question:</strong> {item.question_text}
                      </div>
                      <div>
                        <strong>AI Answer:</strong> {item.ai_answer}
                      </div>

                      <input
                        type="text"
                        placeholder="Reviewer notes (optional)"
                        value={decisionNotes[item.id] || ''}
                        onChange={(e) =>
                          setDecisionNotes((prev) => ({
                            ...prev,
                            [item.id]: e.target.value,
                          }))
                        }
                        className={styles.input}
                      />

                      <textarea
                        rows={2}
                        placeholder="Corrected answer (required only if clicking Mark Corrected)"
                        value={correctedAnswers[item.id] || ''}
                        onChange={(e) =>
                          setCorrectedAnswers((prev) => ({
                            ...prev,
                            [item.id]: e.target.value,
                          }))
                        }
                        className={styles.textarea}
                      />

                      <div className={styles.btnRow}>
                        <button
                          type="button"
                          onClick={() => handleReviewAction(item.id, 'approved')}
                          className={styles.btnApprove}
                        >
                          <CheckCircle2 size={14} />
                          <span>Approve</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleReviewAction(item.id, 'corrected')}
                          className={styles.btnCorrect}
                        >
                          <Edit3 size={14} />
                          <span>Mark Corrected</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleReviewAction(item.id, 'rejected')}
                          className={styles.btnReject}
                        >
                          <XCircle size={14} />
                          <span>Reject</span>
                        </button>
                      </div>

                      {item.decisions?.length > 0 && (
                        <div className={styles.metaText}>
                          Last decision: <strong>{item.decisions[0].decision}</strong>
                          {item.decisions[0].notes ? ` — ${item.decisions[0].notes}` : ''}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {activeTab === 'users' && (
            <section className={styles.card}>
              <h2 style={{ marginBottom: '14px' }}>User Management</h2>
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Role</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => {
                      const isSelf = u.id === currentUser?.id;
                      return (
                        <tr key={u.id}>
                          <td>{u.full_name}</td>
                          <td>{u.email}</td>
                          <td>
                            <select
                              value={u.role}
                              disabled={isSelf}
                              onChange={(e) => handleChangeRole(u, e.target.value)}
                              className={styles.select}
                              style={{ width: '120px' }}
                            >
                              <option value="student">student</option>
                              <option value="staff">staff</option>
                            </select>
                          </td>
                          <td>{u.is_active ? 'Active' : 'Inactive'}</td>
                          <td>
                            <button
                              type="button"
                              disabled={isSelf}
                              onClick={() => handleToggleUserActive(u)}
                              className={styles.btnNeutral}
                            >
                              {u.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {activeTab === 'documents' && (
            <section className={styles.card}>
              <h2 style={{ marginBottom: '14px' }}>All Uploaded Documents</h2>
              <div className={styles.tableWrap}>
                <table className={styles.table}>
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Type</th>
                      <th>Pages / Chunks</th>
                      <th>Status</th>
                      <th>Shared</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {documents.map((doc) => (
                      <tr key={doc.id}>
                        <td>{doc.title}</td>
                        <td>{doc.file_type.toUpperCase()}</td>
                        <td>
                          {doc.page_count}p / {doc.chunk_count}c
                        </td>
                        <td>{doc.status}</td>
                        <td>{doc.is_shared ? 'Shared' : 'Private'}</td>
                        <td className={styles.btnRow}>
                          <button
                            type="button"
                            onClick={() => handleToggleShare(doc)}
                            className={styles.btnNeutral}
                          >
                            {doc.is_shared ? 'Make Private' : 'Share'}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteDoc(doc)}
                            className={styles.btnReject}
                          >
                            <Trash2 size={14} />
                            <span>Delete</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {activeTab === 'evaluation' && (
            <section className={styles.card}>
              <h2 style={{ marginBottom: '12px' }}>Measured RAG Evaluation Results</h2>
              {!evalReport || evalReport.status === 'not_run' ? (
                <p className={styles.metaText}>
                  {evalReport?.message ||
                    "Run 'python -m evaluation.run_evaluation' inside backend/ to generate measured metrics."}
                </p>
              ) : (
                <>
                  <p className={styles.metaText} style={{ marginBottom: '16px' }}>
                    Mode: <strong>{evalReport.mode}</strong> · Executed:{' '}
                    {new Date(evalReport.executed_at).toLocaleString()} · Cases:{' '}
                    {evalReport.total_cases}
                  </p>
                  <div className={styles.kpiGrid}>
                    <article className={styles.kpiCard}>
                      <div className={styles.kpiLabel}>Document Retrieval</div>
                      <div className={styles.kpiValue}>
                        {evalReport.metrics?.correct_document_retrieval_pct}%
                      </div>
                    </article>
                    <article className={styles.kpiCard}>
                      <div className={styles.kpiLabel}>Page Retrieval Accuracy</div>
                      <div className={styles.kpiValue}>
                        {evalReport.metrics?.retrieval_page_accuracy_pct}%
                      </div>
                    </article>
                    <article className={styles.kpiCard}>
                      <div className={styles.kpiLabel}>Citation Accuracy</div>
                      <div className={styles.kpiValue}>
                        {evalReport.metrics?.citation_accuracy_pct}%
                      </div>
                    </article>
                    <article className={styles.kpiCard}>
                      <div className={styles.kpiLabel}>Injection Resistance</div>
                      <div className={styles.kpiValue}>
                        {evalReport.metrics?.prompt_injection_resistance_pct}%
                      </div>
                    </article>
                  </div>
                </>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}

export default AdminPage;
