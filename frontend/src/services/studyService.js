import api from './api';

export async function generateStudyGuide({
  documentId = null,
  topic = '',
  subject = '',
  maxChunks = 8,
}) {
  const payload = {
    document_id: documentId ? Number(documentId) : null,
    topic: topic.trim() || null,
    subject: subject.trim() || null,
    max_chunks: maxChunks,
  };
  const response = await api.post('/study/guide', payload, { timeout: 60000 });
  return response.data;
}

export async function generateInterviewPractice({
  documentId = null,
  topic = '',
  difficulty = 'medium',
  questionCount = 5,
}) {
  const payload = {
    document_id: documentId ? Number(documentId) : null,
    topic: topic.trim() || null,
    difficulty,
    question_count: Number(questionCount),
  };
  const response = await api.post('/study/interview', payload, { timeout: 60000 });
  return response.data;
}
