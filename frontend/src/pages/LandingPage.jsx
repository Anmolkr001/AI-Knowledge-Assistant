import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileText,
  MessageSquareQuote,
  GraduationCap,
  ShieldCheck,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import { checkBackendHealth } from '../services/healthService';
import styles from './LandingPage.module.css';

const FEATURES = [
  {
    icon: FileText,
    title: 'Multi-Format Study Ingestion',
    description:
      'Upload PDF, DOCX, TXT, Markdown, and CSV course materials with page-level metadata preservation.',
  },
  {
    icon: MessageSquareQuote,
    title: 'Grounded Answers & Citations',
    description:
      'Ask natural-language and follow-up questions backed by vector search, cross-encoder reranking, and exact page citations.',
  },
  {
    icon: GraduationCap,
    title: 'Study Guides, Quizzes & Flashcards',
    description:
      'Generate structured revision guides, auto-graded quizzes, flashcards, and placement interview practice.',
  },
  {
    icon: ShieldCheck,
    title: 'Controlled LangGraph & Faculty Review',
    description:
      'Deterministic workflow validation flags unverifiable answers for faculty review and prevents hallucinations.',
  },
];

function LandingPage() {
  const [health, setHealth] = useState(null);
  const [statusState, setStatusState] = useState('loading');
  const [errorMessage, setErrorMessage] = useState('');

  useEffect(() => {
    let isMounted = true;

    async function loadHealth() {
      try {
        const data = await checkBackendHealth();
        if (isMounted) {
          setHealth(data);
          setStatusState('online');
        }
      } catch (err) {
        if (isMounted) {
          setErrorMessage(err.message);
          setStatusState('offline');
        }
      }
    }

    loadHealth();
    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <div className="container">
      <section className={styles.hero}>
        <div className={styles.heroContent}>
          <div className={styles.statusRow}>
            {statusState === 'loading' && (
              <span className={`${styles.statusPill} ${styles.statusLoading}`}>
                <Loader2 size={14} className={styles.spin} />
                Checking FastAPI connection...
              </span>
            )}
            {statusState === 'online' && health && (
              <span className={`${styles.statusPill} ${styles.statusOnline}`}>
                <CheckCircle2 size={14} />
                Backend Connected · {health.environment} ({health.latencyMs} ms)
              </span>
            )}
            {statusState === 'offline' && (
              <span
                className={`${styles.statusPill} ${styles.statusOffline}`}
                title={errorMessage}
              >
                <AlertCircle size={14} />
                Backend Offline — Start FastAPI on port 8000
              </span>
            )}
          </div>

          <h1 className={styles.heroTitle}>
            Study Smarter with Verified, Citation-Backed AI Answers
          </h1>
          <p className={styles.heroSubtitle}>
            AI Knowledge Assistant is a full-stack Retrieval-Augmented Generation
            (RAG) platform for students and faculty. Upload lecture notes, ask
            follow-up questions with exact page citations, and generate quizzes,
            flashcards, and placement interview prep.
          </p>

          <div className={styles.heroActions}>
            <Link to="/register" className={styles.ctaPrimary}>
              <span>Get Started</span>
              <ArrowRight size={18} />
            </Link>
            <Link to="/login" className={styles.ctaSecondary}>
              Student / Faculty Login
            </Link>
            <Link to="/status" className={styles.ctaLink}>
              Inspect API Connection
            </Link>
          </div>
        </div>
      </section>

      <section className={styles.featuresSection} aria-labelledby="features-heading">
        <div className={styles.sectionHeader}>
          <h2 id="features-heading" className={styles.sectionTitle}>
            Platform Architecture &amp; Capabilities
          </h2>
          <p className={styles.sectionSubtitle}>
            Designed incrementally with FastAPI, MySQL, ChromaDB, Sentence
            Transformers, and LangGraph.
          </p>
        </div>

        <div className={styles.featureGrid}>
          {FEATURES.map((item) => {
            const Icon = item.icon;
            return (
              <article key={item.title} className={styles.featureCard}>
                <div className={styles.featureIcon}>
                  <Icon size={22} />
                </div>
                <h3 className={styles.featureTitle}>{item.title}</h3>
                <p className={styles.featureDescription}>{item.description}</p>
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}

export default LandingPage;
