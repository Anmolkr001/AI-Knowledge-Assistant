import api from './api';

export async function uploadDocument({ file, title, subject, isShared }) {
  const formData = new FormData();
  formData.append('file', file);
  if (title && title.trim()) {
    formData.append('title', title.trim());
  }
  if (subject && subject.trim()) {
    formData.append('subject', subject.trim());
  }
  formData.append('is_shared', String(Boolean(isShared)));

  const response = await api.post('/documents/upload', formData, {
    headers: { 'Content-Type': undefined },
  });
  return response.data;
}

export async function listDocuments() {
  const response = await api.get('/documents');
  return response.data;
}

export async function getExtractedDocument(documentId) {
  const response = await api.get(`/documents/${documentId}/extracted`);
  return response.data;
}

export async function getDocumentChunks(documentId) {
  const response = await api.get(`/documents/${documentId}/chunks`);
  return response.data;
}

export async function searchDocuments({ query, topK = 5, subject = '' }) {
  const payload = {
    query: query.trim(),
    top_k: topK,
    subject: subject.trim() || null,
  };
  const response = await api.post('/documents/search', payload);
  return response.data;
}

export async function reuploadDocument(documentId, file) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await api.put(`/documents/${documentId}/reupload`, formData, {
    headers: { 'Content-Type': undefined },
  });
  return response.data;
}

export async function deleteDocument(documentId) {
  const response = await api.delete(`/documents/${documentId}`);
  return response.data;
}
