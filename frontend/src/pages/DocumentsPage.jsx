import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Upload,
  FileText,
  RefreshCw,
  Trash2,
  Eye,
  Layers,
  Search,
  AlertCircle,
  CheckCircle2,
  X,
  UploadCloud,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import {
  deleteDocument,
  getDocumentChunks,
  getExtractedDocument,
  listDocuments,
  reuploadDocument,
  searchDocuments,
  uploadDocument,
} from '../services/documentService';
import styles from './DocumentsPage.module.css';

function formatBytes(bytes) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function DocumentsPage() {
  const { user, isStaff } = useAuth();
  const [documents, setDocuments] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [selectedFile, setSelectedFile] = useState(null);
  const [title, setTitle] = useState('');
  const [subject, setSubject] = useState('');
  const [isShared, setIsShared] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [previewData, setPreviewData] = useState(null);
  const [chunksPreview, setChunksPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const [searchQuery, setSearchQuery] = useState('');
  const [searchSubject, setSearchSubject] = useState('');
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState(null);

  const fileInputRef = useRef(null);
  const reuploadInputRef = useRef(null);
  const [reuploadTargetId, setReuploadTargetId] = useState(null);

  const loadDocuments = useCallback(async () => {
    setLoadingList(true);
    try {
      const rows = await listDocuments();
      setDocuments(rows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  async function handleUpload(event) {
    event.preventDefault();
    setError('');
    setFeedback('');

    if (!selectedFile) {
      setError('Please select a PDF, DOCX, TXT, Markdown, or CSV file.');
      return;
    }

    setUploading(true);
    try {
      const created = await uploadDocument({
        file: selectedFile,
        title,
        subject,
        isShared: isStaff ? isShared : false,
      });
      setFeedback(
        `Indexed "${created.title}" (${created.page_count} segments, ${created.chunk_count} vector chunks stored in ChromaDB).`
      );
      setSelectedFile(null);
      setTitle('');
      setSubject('');
      setIsShared(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handlePreview(documentId) {
    setError('');
    setLoadingPreview(true);
    try {
      const data = await getExtractedDocument(documentId);
      setPreviewData(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingPreview(false);
    }
  }

  async function handleChunksPreview(documentId) {
    setError('');
    setLoadingPreview(true);
    try {
      const data = await getDocumentChunks(documentId);
      setChunksPreview(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingPreview(false);
    }
  }

  async function handleVectorSearch(event) {
    event.preventDefault();
    if (!searchQuery.trim()) return;

    setError('');
    setSearching(true);
    try {
      const data = await searchDocuments({
        query: searchQuery,
        topK: 5,
        subject: searchSubject,
      });
      setSearchResults(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setSearching(false);
    }
  }

  function triggerReupload(documentId) {
    setReuploadTargetId(documentId);
    if (reuploadInputRef.current) {
      reuploadInputRef.current.value = '';
      reuploadInputRef.current.click();
    }
  }

  async function handleReuploadChange(event) {
    const file = event.target.files?.[0];
    if (!file || !reuploadTargetId) return;

    setError('');
    setFeedback('');
    try {
      const updated = await reuploadDocument(reuploadTargetId, file);
      setFeedback(
        `Re-uploaded & re-indexed "${updated.title}" (${updated.chunk_count} vector chunks).`
      );
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    } finally {
      setReuploadTargetId(null);
    }
  }

  async function handleDelete(doc) {
    if (!window.confirm(`Delete "${doc.title}" and its ChromaDB vectors?`)) {
      return;
    }

    setError('');
    setFeedback('');
    try {
      await deleteDocument(doc.id);
      setFeedback(`Deleted "${doc.title}" and cleaned up its vectors.`);
      await loadDocuments();
    } catch (err) {
      setError(err.message);
    }
  }

  function getStatusClass(status) {
    if (status === 'completed') return styles.statusCompleted;
    if (status === 'failed') return styles.statusFailed;
    return styles.statusProcessing;
  }

  return (
    <div className="container">
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Study Documents &amp; Vector Index</h1>
        <p className={styles.subtitle}>
          Upload PDF, DOCX, TXT, Markdown, or CSV files for token-aware
          chunking, Sentence Transformer embeddings, and ChromaDB indexing.
        </p>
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

      <div className={styles.gridLayout}>
        <section className={styles.card}>
          <h2 className={styles.cardTitle}>
            <UploadCloud size={20} />
            <span>Upload &amp; Index Document</span>
          </h2>

          <form onSubmit={handleUpload} className={styles.form}>
            <div className={styles.field}>
              <label htmlFor="doc-file" className={styles.label}>
                Select Study File
              </label>
              <input
                ref={fileInputRef}
                id="doc-file"
                type="file"
                accept=".pdf,.docx,.txt,.md,.markdown,.csv"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className={styles.fileInput}
              />
              <span className={styles.hint}>
                Supported: PDF, DOCX, TXT, MD, CSV (max 20 MB)
              </span>
            </div>

            <div className={styles.field}>
              <label htmlFor="doc-title" className={styles.label}>
                Document Title (optional)
              </label>
              <input
                id="doc-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Operating Systems Unit 2"
                className={styles.input}
              />
            </div>

            <div className={styles.field}>
              <label htmlFor="doc-subject" className={styles.label}>
                Subject / Course (optional)
              </label>
              <input
                id="doc-subject"
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Operating Systems"
                className={styles.input}
              />
            </div>

            {isStaff && (
              <label className={styles.checkboxRow}>
                <input
                  type="checkbox"
                  checked={isShared}
                  onChange={(e) => setIsShared(e.target.checked)}
                />
                <span>Share as course material with all students</span>
              </label>
            )}

            <button
              type="submit"
              disabled={uploading}
              className={styles.submitButton}
            >
              <Upload size={16} />
              <span>
                {uploading ? 'Extracting & Indexing...' : 'Upload & Index'}
              </span>
            </button>
          </form>
        </section>

        <section className={styles.card}>
          <div className={styles.listHeader}>
            <h2 className={styles.cardTitle}>
              <FileText size={20} />
              <span>Accessible Documents ({documents.length})</span>
            </h2>
            <button
              type="button"
              onClick={loadDocuments}
              disabled={loadingList}
              className={styles.refreshBtn}
            >
              <RefreshCw size={14} />
              <span>Refresh</span>
            </button>
          </div>

          <input
            ref={reuploadInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md,.markdown,.csv"
            onChange={handleReuploadChange}
            className={styles.hiddenInput}
          />

          {loadingList ? (
            <p className={styles.hint}>Loading documents...</p>
          ) : documents.length === 0 ? (
            <div className={styles.emptyState}>
              No study documents uploaded yet. Upload your first file on the left.
            </div>
          ) : (
            <div className={styles.docList}>
              {documents.map((doc) => {
                const canManage = isStaff || doc.uploaded_by === user?.id;
                return (
                  <article key={doc.id} className={styles.docItem}>
                    <div className={styles.docTopRow}>
                      <div>
                        <h3 className={styles.docTitle}>{doc.title}</h3>
                        <p className={styles.docFilename}>
                          {doc.original_filename}
                          {doc.subject ? ` · ${doc.subject}` : ''}
                        </p>
                      </div>

                      <div className={styles.badges}>
                        <span className={styles.badge}>{doc.file_type}</span>
                        {doc.is_shared && <span className={styles.badge}>Shared</span>}
                        <span className={getStatusClass(doc.status)}>
                          {doc.status}
                        </span>
                      </div>
                    </div>

                    <div className={styles.metaRow}>
                      <span>Size: {formatBytes(doc.file_size_bytes)}</span>
                      <span>Pages/Sections: {doc.page_count}</span>
                      <span>Chunks: {doc.chunk_count}</span>
                      <span>
                        Uploaded: {new Date(doc.created_at).toLocaleString()}
                      </span>
                    </div>

                    {doc.error_message && (
                      <div className={styles.docError}>
                        Ingestion error: {doc.error_message}
                      </div>
                    )}

                    <div className={styles.actionsRow}>
                      <button
                        type="button"
                        onClick={() => handlePreview(doc.id)}
                        disabled={loadingPreview || doc.status !== 'completed'}
                        className={styles.actionBtn}
                      >
                        <Eye size={14} />
                        <span>View Extracted Text</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleChunksPreview(doc.id)}
                        disabled={loadingPreview || doc.chunk_count === 0}
                        className={styles.actionBtn}
                      >
                        <Layers size={14} />
                        <span>View Chunks ({doc.chunk_count})</span>
                      </button>

                      {canManage && (
                        <>
                          <button
                            type="button"
                            onClick={() => triggerReupload(doc.id)}
                            className={styles.actionBtn}
                          >
                            <RefreshCw size={14} />
                            <span>Re-upload</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(doc)}
                            className={styles.dangerBtn}
                          >
                            <Trash2 size={14} />
                            <span>Delete</span>
                          </button>
                        </>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>

      <section className={`${styles.card} ${styles.searchSection}`}>
        <h2 className={styles.cardTitle}>
          <Search size={20} />
          <span>Test Semantic Vector Search (ChromaDB)</span>
        </h2>

        <form onSubmit={handleVectorSearch} className={styles.searchForm}>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Ask a topic query (e.g., What is CPU scheduling?)..."
            className={styles.input}
            required
            minLength={2}
          />
          <input
            type="text"
            value={searchSubject}
            onChange={(e) => setSearchSubject(e.target.value)}
            placeholder="Optional subject filter"
            className={styles.subjectInput}
          />
          <button
            type="submit"
            disabled={searching}
            className={styles.submitButton}
          >
            <Search size={16} />
            <span>{searching ? 'Searching...' : 'Search Vectors'}</span>
          </button>
        </form>

        {searchResults && (
          <div className={styles.searchResults}>
            <p className={styles.hint}>
              Found {searchResults.total_matches} matching chunk(s) for &ldquo;
              {searchResults.query}&rdquo;
            </p>
            {searchResults.matches.map((match) => (
              <div key={match.chunk_id} className={styles.segmentCard}>
                <div className={styles.segmentHeader}>
                  {match.metadata?.document_name} · Page{' '}
                  {match.metadata?.page_number} · Cosine Similarity:{' '}
                  {(match.similarity_score * 100).toFixed(1)}%
                </div>
                <pre className={styles.segmentText}>{match.text}</pre>
              </div>
            ))}
          </div>
        )}
      </section>

      {previewData && (
        <div className={styles.modalBackdrop} role="dialog" aria-modal="true">
          <div className={styles.modal}>
            <div className={styles.modalHeader}>
              <div>
                <h2>{previewData.title}</h2>
                <p className={styles.docFilename}>
                  {previewData.file_type.toUpperCase()} · {previewData.page_count}{' '}
                  extracted page/section segments
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewData(null)}
                className={styles.closeBtn}
              >
                <X size={16} />
                <span>Close</span>
              </button>
            </div>
            <div className={styles.modalBody}>
              {previewData.segments.map((seg) => (
                <div key={seg.page_number} className={styles.segmentCard}>
                  <div className={styles.segmentHeader}>
                    Page / Section {seg.page_number}
                    {seg.metadata?.section_heading
                      ? ` · ${seg.metadata.section_heading}`
                      : ''}
                  </div>
                  <pre className={styles.segmentText}>{seg.text}</pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {chunksPreview && (
        <div className={styles.modalBackdrop} role="dialog" aria-modal="true">
          <div className={styles.modal}>
            <div className={styles.modalHeader}>
              <div>
                <h2>{chunksPreview.title} — ChromaDB Chunks</h2>
                <p className={styles.docFilename}>
                  {chunksPreview.chunk_count} token-aware chunk(s) stored in
                  ChromaDB
                </p>
              </div>
              <button
                type="button"
                onClick={() => setChunksPreview(null)}
                className={styles.closeBtn}
              >
                <X size={16} />
                <span>Close</span>
              </button>
            </div>
            <div className={styles.modalBody}>
              {chunksPreview.chunks.map((chunk) => (
                <div key={chunk.chunk_id} className={styles.segmentCard}>
                  <div className={styles.segmentHeader}>
                    Chunk #{chunk.metadata?.chunk_index} · Page{' '}
                    {chunk.metadata?.page_number} ·{' '}
                    {chunk.metadata?.token_count} tokens
                  </div>
                  <pre className={styles.segmentText}>{chunk.text}</pre>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default DocumentsPage;
