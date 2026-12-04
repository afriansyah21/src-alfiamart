import api from './client.js';

const AI_REQUEST_TIMEOUT = 20_000;

export async function sendChatMessage({ message, sessionId }) {
  const response = await api.post('/chat', {
    message,
    session_id: sessionId,
    channel: 'web',
  }, { timeout: AI_REQUEST_TIMEOUT });

  return response.data.data;
}

export async function getChatSession(sessionId) {
  const response = await api.get(`/chat/sessions/${encodeURIComponent(sessionId)}`, {
    timeout: AI_REQUEST_TIMEOUT,
  });

  return response.data.data;
}

export async function getSummary({ type, period }) {
  const response = await api.get('/summaries', {
    params: { type, period },
    timeout: AI_REQUEST_TIMEOUT,
  });

  return response.data.data;
}
