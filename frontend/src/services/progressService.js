import api from './api';

export async function fetchStudentDashboard() {
  const response = await api.get('/progress/dashboard');
  return response.data;
}

export async function logStudySession({ topic, documentId = null }) {
  const response = await api.post('/progress/study-session', {
    topic: topic.trim(),
    document_id: documentId ? Number(documentId) : null,
  });
  return response.data;
}
