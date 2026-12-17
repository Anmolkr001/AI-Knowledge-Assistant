import { useCallback, useEffect, useState } from 'react';
import {
  RefreshCw,
  CheckCircle2,
  XCircle,
  Server,
  Database,
  Layers,
} from 'lucide-react';
import { API_BASE_URL } from '../services/api';
import {
  checkBackendHealth,
  checkDatabaseHealth,
  checkVectorStoreHealth,
} from '../services/healthService';
import styles from './StatusPage.module.css';

function StatusPage() {
  const [healthData, setHealthData] = useState(null);
  const [dbHealth, setDbHealth] = useState(null);
  const [dbError, setDbError] = useState('');
  const [vectorHealth, setVectorHealth] = useState(null);
  const [vectorError, setVectorError] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const runHealthCheck = useCallback(async () => {
    setLoading(true);
    setError('');
    setDbError('');
    setVectorError('');

    try {
      const data = await checkBackendHealth();
      setHealthData(data);

      const [dbOutcome, vectorOutcome] = await Promise.allSettled([
        checkDatabaseHealth(),
        checkVectorStoreHealth(),
      ]);

      if (dbOutcome.status === 'fulfilled') {
        setDbHealth(dbOutcome.value);
      } else {
        setDbHealth(null);
        setDbError(dbOutcome.reason?.message || 'MySQL check failed');
      }

      if (vectorOutcome.status === 'fulfilled') {
        setVectorHealth(vectorOutcome.value);
      } else {
        setVectorHealth(null);
        setVectorError(vectorOutcome.reason?.message || 'Vector store check failed');
      }
    } catch (err) {
      setHealthData(null);
      setDbHealth(null);
      setVectorHealth(null);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    runHealthCheck();
  }, [runHealthCheck]);

  return (
    <div className="container">
      <section className={styles.card}>
        <div className={styles.header}>
          <div className={styles.titleGroup}>
            <Server size={24} className={styles.icon} />
            <div>
              <h1 className={styles.title}>
                FastAPI, MySQL &amp; ChromaDB Status
              </h1>
              <p className={styles.subtitle}>
                Target API Base URL: <code>{API_BASE_URL}</code>
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={runHealthCheck}
            disabled={loading}
            className={styles.refreshButton}
          >
            <RefreshCw size={16} className={loading ? styles.spin : ''} />
            <span>{loading ? 'Checking...' : 'Re-check API'}</span>
          </button>
        </div>

        {healthData && !error && (
          <div className={styles.resultSuccess}>
            <div className={styles.banner}>
              <CheckCircle2 size={20} />
              <span>Connected to FastAPI backend successfully</span>
            </div>

            <dl className={styles.metaGrid}>
              <div className={styles.metaItem}>
                <dt>Status</dt>
                <dd>{healthData.status}</dd>
              </div>
              <div className={styles.metaItem}>
                <dt>Application</dt>
                <dd>{healthData.app_name}</dd>
              </div>
              <div className={styles.metaItem}>
                <dt>Environment</dt>
                <dd>{healthData.environment}</dd>
              </div>
              <div className={styles.metaItem}>
                <dt>API Version</dt>
                <dd>{healthData.version}</dd>
              </div>
              <div className={styles.metaItem}>
                <dt>Configured LLM Provider</dt>
                <dd>{healthData.llm_provider}</dd>
              </div>
              <div className={styles.metaItem}>
                <dt>Round-Trip Latency</dt>
                <dd>{healthData.latencyMs} ms</dd>
              </div>
            </dl>
          </div>
        )}

        {healthData && !error && (
          <div className={styles.dbSection}>
            <div className={styles.dbTitleRow}>
              <Database size={18} className={styles.icon} />
              <h2>MySQL Database Connection</h2>
            </div>

            {dbHealth && !dbError && (
              <div className={styles.resultSuccess}>
                <div className={styles.banner}>
                  <CheckCircle2 size={18} />
                  <span>
                    Connected to MySQL schema <code>{dbHealth.database}</code> at{' '}
                    <code>
                      {dbHealth.host}:{dbHealth.port}
                    </code>
                  </span>
                </div>
              </div>
            )}

            {dbError && (
              <div className={styles.resultError}>
                <div className={styles.banner}>
                  <XCircle size={18} />
                  <span>MySQL Connection Failed</span>
                </div>
                <p className={styles.errorText}>{dbError}</p>
              </div>
            )}
          </div>
        )}

        {healthData && !error && (
          <div className={styles.dbSection}>
            <div className={styles.dbTitleRow}>
              <Layers size={18} className={styles.icon} />
              <h2>ChromaDB Vector Store</h2>
            </div>

            {vectorHealth && !vectorError && (
              <div className={styles.resultSuccess}>
                <div className={styles.banner}>
                  <CheckCircle2 size={18} />
                  <span>
                    Collection <code>{vectorHealth.collection_name}</code> ready ·{' '}
                    <strong>{vectorHealth.total_chunks}</strong> indexed chunks (
                    <code>{vectorHealth.embedding_model}</code>)
                  </span>
                </div>
              </div>
            )}

            {vectorError && (
              <div className={styles.resultError}>
                <div className={styles.banner}>
                  <XCircle size={18} />
                  <span>ChromaDB Check Failed</span>
                </div>
                <p className={styles.errorText}>{vectorError}</p>
              </div>
            )}
          </div>
        )}

        {error && (
          <div className={styles.resultError}>
            <div className={styles.banner}>
              <XCircle size={20} />
              <span>Connection Failed</span>
            </div>
            <p className={styles.errorText}>{error}</p>
            <p className={styles.hint}>
              Make sure FastAPI is running inside <code>backend/</code> with{' '}
              <code>uvicorn app.main:app --reload</code> and that{' '}
              <code>CORS_ORIGINS</code> allows your frontend origin.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}

export default StatusPage;
