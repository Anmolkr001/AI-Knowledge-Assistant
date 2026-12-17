import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  MessageSquare,
  GraduationCap,
  ShieldCheck,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { verifyStaffAccess } from '../services/authService';
import styles from './DashboardPage.module.css';

function DashboardPage() {
  const { user, isStaff } = useAuth();
  const [rbacResult, setRbacResult] = useState(null);
  const [rbacError, setRbacError] = useState('');
  const [checkingRbac, setCheckingRbac] = useState(false);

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
            Signed in as <code>{user?.email}</code>. Your JWT session is active
            and verified against MySQL.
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

      <section className={styles.grid}>
        <article className={styles.moduleCard}>
          <FileText size={22} className={styles.cardIcon} />
          <h2>Study Documents</h2>
          <p>
            Upload PDF, DOCX, TXT, Markdown, and CSV study materials and inspect
            extracted page text.
          </p>
          <p style={{ marginTop: '12px' }}>
            <Link to="/documents" style={{ color: 'var(--accent-primary)', fontWeight: 600 }}>
              Open Document Manager →
            </Link>
          </p>
        </article>

        <article className={styles.moduleCard}>
          <MessageSquare size={22} className={styles.cardIcon} />
          <h2>RAG AI Chat</h2>
          <p>
            Ask natural-language questions grounded in your uploaded study
            documents with source excerpts.
          </p>
          <p style={{ marginTop: '12px' }}>
            <Link to="/chat" style={{ color: 'var(--accent-primary)', fontWeight: 600 }}>
              Open AI Study Q&amp;A →
            </Link>
          </p>
        </article>

        <article className={styles.moduleCard}>
          <GraduationCap size={22} className={styles.cardIcon} />
          <h2>Study Tools &amp; Progress</h2>
          <p>
            Study guides, quizzes, flashcards, and progress analytics arrive in{' '}
            <strong>Phases 13–15</strong>.
          </p>
        </article>
      </section>
    </div>
  );
}

export default DashboardPage;
