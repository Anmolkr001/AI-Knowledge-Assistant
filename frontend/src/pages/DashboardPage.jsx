import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  MessageSquare,
  GraduationCap,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Award,
  Clock,
  TrendingUp,
  Layers,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { verifyStaffAccess } from '../services/authService';
import {
  fetchStudentDashboard,
  logStudySession,
} from '../services/progressService';
import styles from './DashboardPage.module.css';

function DashboardPage() {
  const { user, isStaff } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [loadingDash, setLoadingDash] = useState(true);
  const [sessionTopic, setSessionTopic] = useState('');
  const [loggingSession, setLoggingSession] = useState(false);

  const [rbacResult, setRbacResult] = useState(null);
  const [rbacError, setRbacError] = useState('');
  const [checkingRbac, setCheckingRbac] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoadingDash(true);
    try {
      const data = await fetchStudentDashboard();
      setDashboard(data);
    } catch {
      // Keep non-blocking if initial load fails
    } finally {
      setLoadingDash(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  async function handleLogStudySession(event) {
    event.preventDefault();
    if (!sessionTopic.trim()) return;
    setLoggingSession(true);
    try {
      await logStudySession({ topic: sessionTopic });
      setSessionTopic('');
      await loadDashboard();
    } finally {
      setLoggingSession(false);
    }
  }

  async function handleRbacCheck() {
    setCheckingRbac(true);
    setRbacResult(null);
    setRbacError('');

    try {
      const data = await verifyStaffAccess();
      setRbacResult(`Authorized as ${data.role} (${data.email})`);
    } catch (err) {
      setRbacError(err.message);
    } finally {
      setCheckingRbac(false);
    }
  }

  return (
    <div className="container">
      <section className={styles.headerCard}>
        <div>
          <span className={styles.roleBadge}>
            {isStaff ? 'Faculty / Staff Account' : 'Student Account'}
          </span>
          <h1 className={styles.title}>Welcome, {user?.full_name}</h1>
          <p className={styles.subtitle}>
            Signed in as <code>{user?.email}</code>. Track your documents,
            questions, quizzes, flashcards, and study sessions.
          </p>
        </div>

        <div className={styles.rbacBox}>
          <button
            type="button"
            onClick={handleRbacCheck}
            disabled={checkingRbac}
            className={styles.rbacButton}
          >
            <ShieldCheck size={16} />
            <span>
              {checkingRbac ? 'Checking RBAC...' : 'Test Staff RBAC Endpoint'}
            </span>
          </button>

          {rbacResult && (
            <p className={styles.rbacSuccess}>
              <CheckCircle2 size={15} />
              <span>{rbacResult}</span>
            </p>
          )}
          {rbacError && (
            <p className={styles.rbacDenied}>
              <XCircle size={15} />
              <span>{rbacError}</span>
            </p>
          )}
        </div>
      </section>

      {loadingDash ? (
        <p className={styles.emptyText} style={{ marginBottom: '20px' }}>
          Loading learning progress...
        </p>
      ) : (
        dashboard && (
          <>
            <section className={styles.kpiGrid}>
              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>
                  <FileText size={16} />
                  <span>Uploaded Documents</span>
                </div>
                <div className={styles.kpiValue}>
                  {dashboard.total_uploaded_documents}
                </div>
                <p className={styles.kpiSub}>
                  {dashboard.total_accessible_documents} total accessible (incl. shared)
                </p>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>
                  <MessageSquare size={16} />
                  <span>Questions Asked</span>
                </div>
                <div className={styles.kpiValue}>
                  {dashboard.total_questions_asked}
                </div>
                <p className={styles.kpiSub}>Across saved AI chat threads</p>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>
                  <Clock size={16} />
                  <span>Study Sessions</span>
                </div>
                <div className={styles.kpiValue}>
                  {dashboard.total_study_sessions}
                </div>
                <p className={styles.kpiSub}>
                  Guides, quizzes, flashcards &amp; logged study
                </p>
              </article>

              <article className={styles.kpiCard}>
                <div className={styles.kpiLabel}>
                  <Award size={16} />
                  <span>Quiz Performance</span>
                </div>
                <div className={styles.kpiValue}>
                  {dashboard.average_quiz_score}%
                </div>
                <p className={styles.kpiSub}>
                  {dashboard.quizzes_completed} completed quiz(zes)
                </p>
              </article>
            </section>

            <section className={styles.splitGrid}>
              <article className={styles.panel}>
                <div className={styles.panelHeader}>
                  <h2 className={styles.panelTitle}>
                    <Layers size={18} />
                    <span>Flashcard &amp; Topic Learning Progress</span>
                  </h2>
                  <span className={styles.listMeta}>
                    {dashboard.flashcard_mastery.mastery_percentage}% mastered
                  </span>
                </div>

                <div className={styles.progressTrack}>
                  <div
                    className={styles.progressFill}
                    style={{
                      width: `${dashboard.flashcard_mastery.mastery_percentage}%`,
                    }}
                  />
                </div>
                <p className={styles.listMeta} style={{ marginBottom: '14px' }}>
                  Flashcards: {dashboard.flashcard_mastery.know_count} Know ·{' '}
                  {dashboard.flashcard_mastery.review_again_count} Review Again ·{' '}
                  {dashboard.flashcard_mastery.new_count} New (Total:{' '}
                  {dashboard.flashcard_mastery.total})
                </p>

                <form onSubmit={handleLogStudySession} className={styles.sessionForm}>
                  <input
                    type="text"
                    value={sessionTopic}
                    onChange={(e) => setSessionTopic(e.target.value)}
                    placeholder="Log a study session topic (e.g., DBMS Joins)"
                    className={styles.input}
                    minLength={2}
                  />
                  <button
                    type="submit"
                    disabled={loggingSession}
                    className={styles.primaryBtn}
                  >
                    {loggingSession ? 'Saving...' : 'Log Session'}
                  </button>
                </form>

                {dashboard.topic_progress.length === 0 ? (
                  <p className={styles.emptyText}>
                    Ask questions, take quizzes, or log a topic above to track
                    topic progress.
                  </p>
                ) : (
                  <div className={styles.list}>
                    {dashboard.topic_progress.slice(0, 5).map((tp) => (
                      <div key={tp.id} className={styles.listItem}>
                        <div>
                          <div className={styles.listTitle}>{tp.topic}</div>
                          <div className={styles.listMeta}>
                            {tp.study_sessions_count} session(s) ·{' '}
                            {tp.questions_asked_count} question(s) ·{' '}
                            {tp.quizzes_completed_count} quiz(zes)
                          </div>
                        </div>
                        <span className={styles.listMeta}>
                          Avg Quiz: {tp.average_quiz_score}%
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </article>

              <article className={styles.panel}>
                <div className={styles.panelHeader}>
                  <h2 className={styles.panelTitle}>
                    <TrendingUp size={18} />
                    <span>Recent Conversations &amp; Quizzes</span>
                  </h2>
                  <Link to="/chat" className={styles.listMeta}>
                    Open Chat →
                  </Link>
                </div>

                <div className={styles.list} style={{ marginBottom: '16px' }}>
                  {dashboard.recent_conversations.length === 0 ? (
                    <p className={styles.emptyText}>
                      No conversations yet. Start asking questions in AI Chat!
                    </p>
                  ) : (
                    dashboard.recent_conversations.map((conv) => (
                      <Link
                        key={conv.id}
                        to="/chat"
                        className={styles.listItem}
                      >
                        <div>
                          <div className={styles.listTitle}>{conv.title}</div>
                          <div className={styles.listMeta}>
                            {conv.message_count} message(s)
                          </div>
                        </div>
                        <span className={styles.listMeta}>
                          {new Date(conv.updated_at).toLocaleDateString()}
                        </span>
                      </Link>
                    ))
                  )}
                </div>

                {dashboard.recent_quizzes.length > 0 && (
                  <div className={styles.list}>
                    {dashboard.recent_quizzes.map((qz) => (
                      <div key={qz.id} className={styles.listItem}>
                        <div>
                          <div className={styles.listTitle}>
                            Quiz: {qz.topic}
                          </div>
                          <div className={styles.listMeta}>
                            {qz.question_type.toUpperCase()} · {qz.difficulty}
                          </div>
                        </div>
                        <strong>{qz.score}%</strong>
                      </div>
                    ))}
                  </div>
                )}
              </article>
            </section>
          </>
        )
      )}

      <section className={styles.grid}>
        <article className={styles.moduleCard}>
          <FileText size={22} className={styles.cardIcon} />
          <h2>Study Documents</h2>
          <p>
            Upload PDF, DOCX, TXT, Markdown, and CSV study materials and inspect
            indexed vector chunks.
          </p>
          <Link to="/documents" className={styles.actionLink}>
            Open Document Manager →
          </Link>
        </article>

        <article className={styles.moduleCard}>
          <MessageSquare size={22} className={styles.cardIcon} />
          <h2>RAG AI Chat</h2>
          <p>
            Ask multi-turn questions grounded in your notes with verified
            page-level citations.
          </p>
          <Link to="/chat" className={styles.actionLink}>
            Open AI Study Q&amp;A →
          </Link>
        </article>

        <article className={styles.moduleCard}>
          <GraduationCap size={22} className={styles.cardIcon} />
          <h2>Study Tools</h2>
          <p>
            Generate study guides, graded quizzes, flashcards, and placement
            interview practice.
          </p>
          <Link to="/study" className={styles.actionLink}>
            Open Study Tools →
          </Link>
        </article>
      </section>
    </div>
  );
}

export default DashboardPage;
