import api from './api';

export async function fetchAdminOverview() {
  const response = await api.get('/admin/overview');
  return response.data;
}

export async function listAdminUsers() {
  const response = await api.get('/admin/users');
  return response.data;
}

export async function updateAdminUser(userId, payload) {
  const response = await api.patch(`/admin/users/${userId}`, payload);
  return response.data;
}

export async function listAdminDocuments() {
  const response = await api.get('/admin/documents');
  return response.data;
}

export async function updateAdminDocumentShare(documentId, isShared) {
  const response = await api.patch(`/admin/documents/${documentId}`, {
    is_shared: isShared,
  });
  return response.data;
}

export async function listReviewQueue(statusFilter = '') {
  const params = statusFilter ? { status: statusFilter } : {};
  const response = await api.get('/reviews/queue', { params });
  return response.data;
}

export async function submitReviewDecision(reviewId, payload) {
  const response = await api.post(`/reviews/${reviewId}/decision`, payload);
  return response.data;
}

export async function flagMessageForReview(messageId, reason) {
  const response = await api.post('/reviews/flag', {
    message_id: messageId,
    reason,
  });
  return response.data;
}

export async function fetchEvaluationReport() {
  const response = await api.get('/admin/evaluation');
  return response.data;
}
