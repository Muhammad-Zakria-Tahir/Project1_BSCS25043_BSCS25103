import { ApiError } from './errors';

const BASE = '/api/v1';
const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

const DEFAULT_MESSAGES = {
  401: 'You are not logged in, or your session expired.',
  403: 'You do not have permission to do that.',
  404: 'Not found.',
  429: 'Too many attempts. Please wait a minute and try again.',
  502: 'The server is unreachable. Try again later.',
  503: 'The server is unavailable. Try again later.',
};

async function realRequest(method, path, body) {
  const options = { method, credentials: 'include', headers: {} };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(BASE + path, options);
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection.');
  }

  let json = null;
  try {
    json = await res.json();
  } catch {
    /* body is not JSON */
  }

  if (!res.ok) {
    const message =
      (json && json.error) ||
      DEFAULT_MESSAGES[res.status] ||
      'Something went wrong (' + res.status + ').';
    throw new ApiError(res.status, message);
  }

  return json && json.data !== undefined ? json.data : json;
}

async function request(method, path, body) {
  if (USE_MOCK) {
    const { mockRequest } = await import('./mock');
    return mockRequest(method, path, body);
  }
  return realRequest(method, path, body);
}

export const api = {
  health: () => request('GET', '/health'),
  register: (username, email, password) =>
    request('POST', '/auth/register', { username, email, password }),
  login: (username, password) =>
    request('POST', '/auth/login', { username, password }),
  logout: () => request('POST', '/auth/logout'),
  me: () => request('GET', '/auth/me'),
  changePassword: (current_password, new_password) =>
    request('PUT', '/auth/password', { current_password, new_password }),
  listRequests: () => request('GET', '/requests'),
  createRequest: (data) => request('POST', '/requests', data),
  updateStatus: (id, status) =>
    request('PATCH', '/requests/' + id, { status }),
  deleteRequest: (id) => request('DELETE', '/requests/' + id),
};