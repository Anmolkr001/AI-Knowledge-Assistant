import api from './api';

export async function listConversations() {
  const response = await api.get('/conversations');
  return response.data;
}

export async function createConversation(title = null) {
  const response = await api.post('/conversations', { title });
  return response.data;
}

export async function getConversationDetail(conversationId) {
  const response = await api.get(`/conversations/${conversationId}`);
  return response.data;
}

export async function renameConversation(conversationId, title) {
  const response = await api.patch(`/conversations/${conversationId}`, { title });
  return response.data;
}

export async function deleteConversation(conversationId) {
  const response = await api.delete(`/conversations/${conversationId}`);
  return response.data;
}
