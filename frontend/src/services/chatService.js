import api from './api';

export async function askQuestion({
  question,
  conversationId = null,
  documentIds = null,
  subject = '',
  topK = 5,
}) {
  const payload = {
    question: question.trim(),
    conversation_id: conversationId || null,
    document_ids: documentIds && documentIds.length > 0 ? documentIds : null,
    subject: subject && subject.trim() ? subject.trim() : null,
    top_k: topK,
  };

  const response = await api.post('/chat/ask', payload, {
    timeout: 60000,
  });
  return response.data;
}
