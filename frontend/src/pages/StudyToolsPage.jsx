import { useCallback, useEffect, useState } from 'react';
import {
  BookOpen,
  Briefcase,
  CheckSquare,
  Layers,
  Sparkles,
  Download,
  Copy,
  Check,
  AlertCircle,
  CheckCircle2,
  RotateCcw,
  Trash2,
} from 'lucide-react';
import { listDocuments } from '../services/documentService';
import {
  deleteFlashcard,
  generateFlashcards,
  listFlashcards,
  markFlashcardProgress,
} from '../services/flashcardService';
import {
  generateQuiz,
  listQuizzes,
  submitQuiz,
} from '../services/quizService';
import {
  generateInterviewPractice,
  generateStudyGuide,
} from '../services/studyService';
import styles from './StudyToolsPage.module.css';

function studyGuideToMarkdown(guide) {
  const lines = [`# ${guide.title}`, '', `**Topic:** ${guide.topic}`, ''];
  if (guide.chapter_summaries?.length) {
    lines.push('## Chapter Summaries', ...guide.chapter_summaries.map((s) => `- ${s}`), '');
  }
  if (guide.important_concepts?.length) {
    lines.push(
      '## Important Concepts',
      ...guide.important_concepts.map((c) => `- **${c.name}:** ${c.explanation}`),
      ''
    );
  }
  if (guide.key_definitions?.length) {
    lines.push(
      '## Key Definitions',
      ...guide.key_definitions.map((d) => `- **${d.term}:** ${d.definition}`),
      ''
    );
  }
  if (guide.important_formulas?.length) {
    lines.push('## Important Formulas', ...guide.important_formulas.map((f) => `- ${f}`), '');
  }
  if (guide.revision_notes?.length) {
    lines.push('## Revision Notes', ...guide.revision_notes.map((n) => `- ${n}`), '');
  }
  if (guide.exam_preparation_points?.length) {
    lines.push(
      '## Exam Preparation Points',
      ...guide.exam_preparation_points.map((p) => `- ${p}`),
      ''
    );
  }
  if (guide.citations?.length) {
    lines.push('## Sources', ...guide.citations.map((c) => `- ${c.citation_label}`), '');
  }
  return lines.join('\n');
}

function StudyToolsPage() {
  const [activeTab, setActiveTab] = useState('guide');
  const [documents, setDocuments] = useState([]);

  const [documentId, setDocumentId] = useState('');
  const [topic, setTopic] = useState('');
  const [subject, setSubject] = useState('');
  const [difficulty, setDifficulty] = useState('medium');
  const [questionCount, setQuestionCount] = useState(5);
  const [quizType, setQuizType] = useState('mcq');
  const [flashcardCount, setFlashcardCount] = useState(6);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Study guide & interview state
  const [studyGuide, setStudyGuide] = useState(null);
  const [interviewSet, setInterviewSet] = useState(null);
  const [revealedAnswers, setRevealedAnswers] = useState({});
  const [copied, setCopied] = useState(false);

  // Quiz state
  const [quizSession, setQuizSession] = useState(null);
  const [quizAnswers, setQuizAnswers] = useState({});
  const [quizResult, setQuizResult] = useState(null);
  const [quizHistory, setQuizHistory] = useState([]);

  // Flashcards state
  const [flashcardDeck, setFlashcardDeck] = useState({
    total: 0,
    know_count: 0,
    review_again_count: 0,
    new_count: 0,
    cards: [],
  });
  const [cardStatusFilter, setCardStatusFilter] = useState('');
  const [flippedCards, setFlippedCards] = useState({});

  const loadQuizHistory = useCallback(async () => {
    try {
      const rows = await listQuizzes();
      setQuizHistory(rows);
    } catch {
      // Non-blocking
    }
  }, []);

  const loadFlashcards = useCallback(async (statusFilter = '') => {
    try {
      const data = await listFlashcards({ status: statusFilter });
      setFlashcardDeck(data);
    } catch {
      // Non-blocking
    }
  }, []);

  useEffect(() => {
    listDocuments()
      .then((rows) =>
        setDocuments(rows.filter((d) => d.status === 'completed' && d.chunk_count > 0))
      )
      .catch(() => {});
    loadQuizHistory();
    loadFlashcards();
  }, [loadQuizHistory, loadFlashcards]);

  async function handleGenerateGuide(event) {
    event.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await generateStudyGuide({ documentId, topic, subject });
      setStudyGuide(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateInterview(event) {
    event.preventDefault();
    setError('');
    setRevealedAnswers({});
    setLoading(true);
    try {
      const data = await generateInterviewPractice({
        documentId,
        topic,
        difficulty,
        questionCount,
      });
      setInterviewSet(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateQuiz(event) {
    event.preventDefault();
    setError('');
    setQuizResult(null);
    setQuizAnswers({});
    setLoading(true);
    try {
      const session = await generateQuiz({
        documentId,
        topic,
        difficulty,
        questionType: quizType,
        numQuestions: questionCount,
      });
      setQuizSession(session);
      await loadQuizHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmitQuiz(event) {
    event.preventDefault();
    if (!quizSession) return;
    setError('');
    setLoading(true);
    try {
      const payload = quizSession.questions.map((q) => ({
        question_id: q.id,
        submitted_answer: quizAnswers[q.id] || '',
      }));
      const result = await submitQuiz(quizSession.id, payload);
      setQuizResult(result);
      await loadQuizHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateFlashcards(event) {
    event.preventDefault();
    setError('');
    setLoading(true);
    try {
      await generateFlashcards({
        documentId,
        topic,
        numCards: flashcardCount,
      });
      await loadFlashcards(cardStatusFilter);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleMarkCard(cardId, status) {
    setError('');
    try {
      await markFlashcardProgress(cardId, status);
      await loadFlashcards(cardStatusFilter);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteCard(cardId) {
    setError('');
    try {
      await deleteFlashcard(cardId);
      await loadFlashcards(cardStatusFilter);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCopyMarkdown() {
    if (!studyGuide) return;
    await navigator.clipboard.writeText(studyGuideToMarkdown(studyGuide));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  function handleDownloadMarkdown() {
    if (!studyGuide) return;
    const blob = new Blob([studyGuideToMarkdown(studyGuide)], {
      type: 'text/markdown;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${studyGuide.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="container">
      <div className={styles.pageHeader}>
        <h1 className={styles.title}>Study Tools</h1>
        <p className={styles.subtitle}>
          Generate study guides, placement interview practice, graded quizzes,
          and tracked flashcards from your uploaded documents.
        </p>
      </div>

      <div className={styles.tabs} role="tablist">
        <button
          type="button"
          onClick={() => {
            setActiveTab('guide');
            setError('');
          }}
          className={activeTab === 'guide' ? styles.tabBtnActive : styles.tabBtn}
        >
          <BookOpen size={16} />
          <span>Study Guide Generator</span>
        </button>

        <button
          type="button"
          onClick={() => {
            setActiveTab('quizzes');
            setError('');
          }}
          className={activeTab === 'quizzes' ? styles.tabBtnActive : styles.tabBtn}
        >
          <CheckSquare size={16} />
          <span>Quiz Generator</span>
        </button>

        <button
          type="button"
          onClick={() => {
            setActiveTab('flashcards');
            setError('');
          }}
          className={activeTab === 'flashcards' ? styles.tabBtnActive : styles.tabBtn}
        >
          <Layers size={16} />
          <span>Flashcard Generator</span>
        </button>

        <button
          type="button"
          onClick={() => {
            setActiveTab('interview');
            setError('');
          }}
          className={activeTab === 'interview' ? styles.tabBtnActive : styles.tabBtn}
        >
          <Briefcase size={16} />
          <span>Placement Interview Practice</span>
        </button>
      </div>

      {error && (
        <div className={styles.errorBox} role="alert">
          <AlertCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {activeTab === 'guide' && (
        <div className={styles.layout}>
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>
              <Sparkles size={18} />
              <span>Configure Study Guide</span>
            </h2>
            <form onSubmit={handleGenerateGuide} className={styles.form}>
              <div className={styles.field}>
                <label htmlFor="sg-doc" className={styles.label}>
                  Select Document (recommended)
                </label>
                <select
                  id="sg-doc"
                  value={documentId}
                  onChange={(e) => setDocumentId(e.target.value)}
                  className={styles.select}
                >
                  <option value="">Search across all documents by topic</option>
                  {documents.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="sg-topic" className={styles.label}>
                  Topic / Chapter Focus
                </label>
                <input
                  id="sg-topic"
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., Process Scheduling & Deadlocks"
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="sg-subject" className={styles.label}>
                  Subject Filter (optional)
                </label>
                <input
                  id="sg-subject"
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g., Operating Systems"
                  className={styles.input}
                />
              </div>

              <button type="submit" disabled={loading} className={styles.submitBtn}>
                <BookOpen size={16} />
                <span>{loading ? 'Generating Study Guide...' : 'Generate Study Guide'}</span>
              </button>
            </form>
          </section>

          <section className={styles.card}>
            {!studyGuide ? (
              <div className={styles.emptyState}>
                Select a study document or enter a topic on the left to generate
                summaries, key concepts, definitions, formulas, and exam prep points.
              </div>
            ) : (
              <div>
                <div className={styles.resultHeader}>
                  <div>
                    <h2 className={styles.resultTitle}>{studyGuide.title}</h2>
                    <p className={styles.resultMeta}>
                      Topic: {studyGuide.topic} · Model: {studyGuide.model_used}
                    </p>
                  </div>
                  <div className={styles.actionRow}>
                    <button
                      type="button"
                      onClick={handleCopyMarkdown}
                      className={styles.secondaryBtn}
                    >
                      {copied ? <Check size={14} /> : <Copy size={14} />}
                      <span>{copied ? 'Copied' : 'Copy Markdown'}</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleDownloadMarkdown}
                      className={styles.secondaryBtn}
                    >
                      <Download size={14} />
                      <span>Download .md</span>
                    </button>
                  </div>
                </div>

                {studyGuide.chapter_summaries?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Chapter Summaries</h3>
                    <ul className={styles.bulletList}>
                      {studyGuide.chapter_summaries.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {studyGuide.important_concepts?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Important Concepts</h3>
                    <div className={styles.conceptGrid}>
                      {studyGuide.important_concepts.map((c, idx) => (
                        <div key={idx} className={styles.subCard}>
                          <div className={styles.subCardTitle}>{c.name}</div>
                          <p className={styles.subCardBody}>{c.explanation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {studyGuide.key_definitions?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Key Definitions</h3>
                    <div className={styles.conceptGrid}>
                      {studyGuide.key_definitions.map((d, idx) => (
                        <div key={idx} className={styles.subCard}>
                          <div className={styles.subCardTitle}>{d.term}</div>
                          <p className={styles.subCardBody}>{d.definition}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {studyGuide.important_formulas?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Important Formulas</h3>
                    <ul className={styles.bulletList}>
                      {studyGuide.important_formulas.map((f, idx) => (
                        <li key={idx}>
                          <code>{f}</code>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {studyGuide.revision_notes?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Revision Notes</h3>
                    <ul className={styles.bulletList}>
                      {studyGuide.revision_notes.map((n, idx) => (
                        <li key={idx}>{n}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {studyGuide.exam_preparation_points?.length > 0 && (
                  <div className={styles.sectionBlock}>
                    <h3 className={styles.sectionHeading}>Exam Preparation Points</h3>
                    <ul className={styles.bulletList}>
                      {studyGuide.exam_preparation_points.map((p, idx) => (
                        <li key={idx}>{p}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {studyGuide.citations?.length > 0 && (
                  <div className={styles.citationsWrap}>
                    <h3 className={styles.sectionHeading}>Source References</h3>
                    <div className={styles.citationList}>
                      {studyGuide.citations.map((cit) => (
                        <span key={cit.citation_id} className={styles.citationTag}>
                          {cit.citation_label}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === 'quizzes' && (
        <div className={styles.layout}>
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>
              <CheckSquare size={18} />
              <span>Generate Quiz</span>
            </h2>
            <form onSubmit={handleGenerateQuiz} className={styles.form}>
              <div className={styles.field}>
                <label htmlFor="qz-doc" className={styles.label}>
                  Document
                </label>
                <select
                  id="qz-doc"
                  value={documentId}
                  onChange={(e) => setDocumentId(e.target.value)}
                  className={styles.select}
                >
                  <option value="">Search across all documents</option>
                  {documents.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="qz-topic" className={styles.label}>
                  Topic
                </label>
                <input
                  id="qz-topic"
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., CPU Scheduling"
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="qz-type" className={styles.label}>
                  Question Type
                </label>
                <select
                  id="qz-type"
                  value={quizType}
                  onChange={(e) => setQuizType(e.target.value)}
                  className={styles.select}
                >
                  <option value="mcq">Multiple Choice (MCQ)</option>
                  <option value="true_false">True or False</option>
                  <option value="short_answer">Short Answer</option>
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="qz-diff" className={styles.label}>
                  Difficulty
                </label>
                <select
                  id="qz-diff"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className={styles.select}
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="qz-count" className={styles.label}>
                  Number of Questions
                </label>
                <select
                  id="qz-count"
                  value={questionCount}
                  onChange={(e) => setQuestionCount(Number(e.target.value))}
                  className={styles.select}
                >
                  <option value={3}>3 Questions</option>
                  <option value={5}>5 Questions</option>
                  <option value={8}>8 Questions</option>
                  <option value={10}>10 Questions</option>
                </select>
              </div>

              <button type="submit" disabled={loading} className={styles.submitBtn}>
                <CheckSquare size={16} />
                <span>{loading ? 'Generating Quiz...' : 'Start New Quiz'}</span>
              </button>
            </form>

            {quizHistory.length > 0 && (
              <div className={styles.historyList}>
                <strong style={{ fontSize: '0.86rem' }}>Recent Attempts</strong>
                {quizHistory.slice(0, 5).map((item) => (
                  <div key={item.id} className={styles.historyItem}>
                    <span>{item.topic}</span>
                    <span>
                      {item.score !== null ? `${item.score}%` : 'In Progress'}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className={styles.card}>
            {!quizSession ? (
              <div className={styles.emptyState}>
                Configure your topic, question type, and difficulty on the left
                to generate a programmatically graded quiz.
              </div>
            ) : quizResult ? (
              <div>
                <div className={styles.scoreBanner}>
                  <div>
                    <strong>Quiz Graded: {quizResult.topic}</strong>
                    <div className={styles.resultMeta}>
                      {quizResult.correct_count} / {quizResult.total_questions} exact
                      correct
                    </div>
                  </div>
                  <strong style={{ fontSize: '1.35rem' }}>
                    Score: {quizResult.score_percentage}%
                  </strong>
                </div>

                <div className={styles.quizList}>
                  {quizResult.results.map((item, idx) => (
                    <article key={item.question_id} className={styles.quizQuestionCard}>
                      <div className={styles.interviewTop}>
                        <span className={item.is_correct ? styles.gradePass : styles.gradeFail}>
                          {item.is_correct
                            ? 'Correct'
                            : item.score_awarded > 0
                            ? `Partial (${item.score_awarded})`
                            : 'Incorrect'}
                        </span>
                        <span className={styles.resultMeta}>
                          {item.source_reference?.label}
                        </span>
                      </div>
                      <p className={styles.questionText}>
                        Q{idx + 1}. {item.question_text}
                      </p>
                      <p className={styles.subCardBody}>
                        <strong>Your answer:</strong> {item.submitted_answer || '(blank)'}
                      </p>
                      <p className={styles.subCardBody}>
                        <strong>Correct answer:</strong> {item.correct_answer}
                      </p>
                      {item.explanation && (
                        <p className={styles.subCardBody} style={{ marginTop: '6px' }}>
                          <strong>Explanation:</strong> {item.explanation}
                        </p>
                      )}
                    </article>
                  ))}
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmitQuiz} className={styles.quizList}>
                <div className={styles.resultHeader}>
                  <div>
                    <h2 className={styles.resultTitle}>{quizSession.topic}</h2>
                    <p className={styles.resultMeta}>
                      {quizSession.question_type.toUpperCase()} · {quizSession.difficulty} ·{' '}
                      {quizSession.total_questions} question(s)
                    </p>
                  </div>
                </div>

                {quizSession.questions.map((q, idx) => (
                  <article key={q.id} className={styles.quizQuestionCard}>
                    <p className={styles.questionText}>
                      Q{idx + 1}. {q.question_text}
                    </p>

                    {q.options && q.options.length > 0 ? (
                      <div className={styles.optionsList}>
                        {q.options.map((opt) => (
                          <label key={opt} className={styles.optionRow}>
                            <input
                              type="radio"
                              name={`q-${q.id}`}
                              value={opt}
                              checked={quizAnswers[q.id] === opt}
                              onChange={(e) =>
                                setQuizAnswers((prev) => ({
                                  ...prev,
                                  [q.id]: e.target.value,
                                }))
                              }
                            />
                            <span>{opt}</span>
                          </label>
                        ))}
                      </div>
                    ) : (
                      <input
                        type="text"
                        value={quizAnswers[q.id] || ''}
                        onChange={(e) =>
                          setQuizAnswers((prev) => ({
                            ...prev,
                            [q.id]: e.target.value,
                          }))
                        }
                        placeholder="Type your short answer..."
                        className={styles.input}
                      />
                    )}
                  </article>
                ))}

                <button type="submit" disabled={loading} className={styles.submitBtn}>
                  <CheckCircle2 size={16} />
                  <span>{loading ? 'Grading...' : 'Submit Quiz for Grading'}</span>
                </button>
              </form>
            )}
          </section>
        </div>
      )}

      {activeTab === 'flashcards' && (
        <div className={styles.layout}>
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>
              <Layers size={18} />
              <span>Generate Flashcards</span>
            </h2>
            <form onSubmit={handleGenerateFlashcards} className={styles.form}>
              <div className={styles.field}>
                <label htmlFor="fc-doc" className={styles.label}>
                  Document
                </label>
                <select
                  id="fc-doc"
                  value={documentId}
                  onChange={(e) => setDocumentId(e.target.value)}
                  className={styles.select}
                >
                  <option value="">Search across all documents</option>
                  {documents.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="fc-topic" className={styles.label}>
                  Topic
                </label>
                <input
                  id="fc-topic"
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., Memory Management & Paging"
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="fc-count" className={styles.label}>
                  Number of Flashcards
                </label>
                <select
                  id="fc-count"
                  value={flashcardCount}
                  onChange={(e) => setFlashcardCount(Number(e.target.value))}
                  className={styles.select}
                >
                  <option value={4}>4 Cards</option>
                  <option value={6}>6 Cards</option>
                  <option value={10}>10 Cards</option>
                </select>
              </div>

              <button type="submit" disabled={loading} className={styles.submitBtn}>
                <Layers size={16} />
                <span>{loading ? 'Generating Cards...' : 'Generate Flashcards'}</span>
              </button>
            </form>
          </section>

          <section className={styles.card}>
            <div className={styles.statsRow}>
              <div className={styles.statPill}>
                <strong>{flashcardDeck.total}</strong>Total
              </div>
              <div className={styles.statPill}>
                <strong>{flashcardDeck.know_count}</strong>Know
              </div>
              <div className={styles.statPill}>
                <strong>{flashcardDeck.review_again_count}</strong>Review Again
              </div>
              <div className={styles.statPill}>
                <strong>{flashcardDeck.new_count}</strong>New
              </div>
            </div>

            <div className={styles.actionRow} style={{ marginBottom: '16px' }}>
              {[
                { label: 'All', val: '' },
                { label: 'New', val: 'new' },
                { label: 'Review Again', val: 'review_again' },
                { label: 'Know', val: 'know' },
              ].map((flt) => (
                <button
                  key={flt.label}
                  type="button"
                  onClick={() => {
                    setCardStatusFilter(flt.val);
                    loadFlashcards(flt.val);
                  }}
                  className={
                    cardStatusFilter === flt.val ? styles.tabBtnActive : styles.secondaryBtn
                  }
                >
                  {flt.label}
                </button>
              ))}
            </div>

            {flashcardDeck.cards.length === 0 ? (
              <div className={styles.emptyState}>
                No flashcards in this view yet. Generate a deck on the left!
              </div>
            ) : (
              <div className={styles.flashcardGrid}>
                {flashcardDeck.cards.map((card) => {
                  const isFlipped = Boolean(flippedCards[card.id]);
                  return (
                    <article key={card.id} className={styles.flashcard}>
                      <div
                        className={styles.flashcardBody}
                        onClick={() =>
                          setFlippedCards((prev) => ({
                            ...prev,
                            [card.id]: !prev[card.id],
                          }))
                        }
                      >
                        <div className={styles.interviewTop}>
                          <span className={styles.categoryBadge}>{card.status}</span>
                          <span className={styles.resultMeta}>
                            Reviews: {card.review_count}
                          </span>
                        </div>
                        <p className={styles.questionText}>
                          {isFlipped ? card.answer : card.question}
                        </p>
                        <p className={styles.resultMeta}>
                          {isFlipped
                            ? `Source: ${card.source_citation?.label || card.topic}`
                            : 'Click card to reveal answer'}
                        </p>
                      </div>

                      <div className={styles.flashcardActions}>
                        <button
                          type="button"
                          onClick={() => handleMarkCard(card.id, 'know')}
                          className={styles.knowBtn}
                        >
                          <CheckCircle2 size={14} />
                          <span>Know</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleMarkCard(card.id, 'review_again')}
                          className={styles.reviewBtn}
                        >
                          <RotateCcw size={14} />
                          <span>Review Again</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteCard(card.id)}
                          className={styles.secondaryBtn}
                          aria-label="Delete flashcard"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === 'interview' && (
        <div className={styles.layout}>
          <section className={styles.card}>
            <h2 className={styles.cardTitle}>
              <Briefcase size={18} />
              <span>Interview Practice Setup</span>
            </h2>
            <form onSubmit={handleGenerateInterview} className={styles.form}>
              <div className={styles.field}>
                <label htmlFor="ip-doc" className={styles.label}>
                  Technical Document (optional)
                </label>
                <select
                  id="ip-doc"
                  value={documentId}
                  onChange={(e) => setDocumentId(e.target.value)}
                  className={styles.select}
                >
                  <option value="">All accessible technical documents</option>
                  {documents.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="ip-topic" className={styles.label}>
                  Topic
                </label>
                <input
                  id="ip-topic"
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., DBMS Normalization, OS Deadlocks"
                  className={styles.input}
                />
              </div>

              <div className={styles.field}>
                <label htmlFor="ip-diff" className={styles.label}>
                  Difficulty Level
                </label>
                <select
                  id="ip-diff"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className={styles.select}
                >
                  <option value="easy">Easy (Foundational)</option>
                  <option value="medium">Medium (Campus Placement)</option>
                  <option value="hard">Hard (Deep Technical)</option>
                </select>
              </div>

              <div className={styles.field}>
                <label htmlFor="ip-count" className={styles.label}>
                  Number of Questions
                </label>
                <select
                  id="ip-count"
                  value={questionCount}
                  onChange={(e) => setQuestionCount(Number(e.target.value))}
                  className={styles.select}
                >
                  <option value={3}>3 Questions</option>
                  <option value={5}>5 Questions</option>
                  <option value={8}>8 Questions</option>
                </select>
              </div>

              <button type="submit" disabled={loading} className={styles.submitBtn}>
                <Briefcase size={16} />
                <span>
                  {loading ? 'Generating Questions...' : 'Generate Interview Questions'}
                </span>
              </button>
            </form>
          </section>

          <section className={styles.card}>
            {!interviewSet ? (
              <div className={styles.emptyState}>
                Generate technical and conceptual placement interview questions
                with follow-ups and model answers from your uploaded notes.
              </div>
            ) : (
              <div>
                <div className={styles.resultHeader}>
                  <div>
                    <h2 className={styles.resultTitle}>
                      Placement Interview Practice — {interviewSet.topic}
                    </h2>
                    <p className={styles.resultMeta}>
                      Difficulty: {interviewSet.difficulty} ·{' '}
                      {interviewSet.questions.length} question(s)
                    </p>
                  </div>
                </div>

                <div className={styles.interviewList}>
                  {interviewSet.questions.map((item, idx) => (
                    <article key={idx} className={styles.interviewCard}>
                      <div className={styles.interviewTop}>
                        <span className={styles.categoryBadge}>{item.category}</span>
                        <span className={styles.resultMeta}>{item.source_reference}</span>
                      </div>
                      <p className={styles.questionText}>
                        Q{idx + 1}. {item.question}
                      </p>

                      {item.follow_up_questions?.length > 0 && (
                        <ul className={styles.bulletList} style={{ marginBottom: '10px' }}>
                          {item.follow_up_questions.map((fq, fIdx) => (
                            <li key={fIdx}>
                              <strong>Follow-up:</strong> {fq}
                            </li>
                          ))}
                        </ul>
                      )}

                      <button
                        type="button"
                        onClick={() =>
                          setRevealedAnswers((prev) => ({
                            ...prev,
                            [idx]: !prev[idx],
                          }))
                        }
                        className={styles.answerToggle}
                      >
                        {revealedAnswers[idx] ? 'Hide Model Answer' : 'Show Model Answer'}
                      </button>

                      {revealedAnswers[idx] && (
                        <div className={styles.modelAnswerBox}>
                          <strong>Model Answer:</strong> {item.model_answer}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

export default StudyToolsPage;
