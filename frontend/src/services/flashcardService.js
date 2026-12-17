import api from './api';

export async function generateFlashcards({
  documentId = null,
  topic = '',
  numCards = 6,
}) {
  const payload = {
    document_id: documentId ? Number(documentId) : null,
    topic: topic.trim() || null,
    num_cards: Number(numCards),
  };
  const response = await api.post('/flashcards/generate', payload, {
    timeout: 60000,
  });
  return response.data;
}

export async function listFlashcards({ topic = '', status = '' } = {}) {
  const params = {};
  if (topic.trim()) params.topic = topic.trim();
  if (status) params.status = status;
  const response = await api.get('/flashcards', { params });
  return response.data;
}

export async function markFlashcardProgress(flashcardId, status) {
  const response = await api.patch(`/flashcards/${flashcardId}/progress`, {
    status,
  });
  return response.data;
}

export async function deleteFlashcard(flashcardId) {
  const response = await api.delete(`/flashcards/${flashcardId}`);
  return response.data;
}
