import api from './api';

export async function generateQuiz({
  documentId = null,
  topic = '',
  difficulty = 'medium',
  questionType = 'mcq',
  numQuestions = 5,
}) {
  const payload = {
    document_id: documentId ? Number(documentId) : null,
    topic: topic.trim() || null,
    difficulty,
    question_type: questionType,
    num_questions: Number(numQuestions),
  };
  const response = await api.post('/quizzes/generate', payload, { timeout: 60000 });
  return response.data;
}

export async function listQuizzes() {
  const response = await api.get('/quizzes');
  return response.data;
}

export async function submitQuiz(sessionId, answers) {
  const response = await api.post(`/quizzes/${sessionId}/submit`, { answers });
  return response.data;
}
