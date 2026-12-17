import api from './api';

export async function checkBackendHealth() {
  const startTime = performance.now();
  const response = await api.get('/health');
  const latencyMs = Math.round(performance.now() - startTime);

  return {
    ...response.data,
    latencyMs,
  };
}

export async function checkDatabaseHealth() {
  const response = await api.get('/health/db');
  return response.data;
}

export async function checkVectorStoreHealth() {
  const response = await api.get('/health/vector-store');
  return response.data;
}
