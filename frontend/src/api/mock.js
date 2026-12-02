import { ApiError } from './errors';

let users = [
  { id: 1, username: 'warden', password: 'mock-admin-pass', role: 'admin' },
  { id: 2, username: 'student', password: 'mock-student-pass', role: 'user' },
];

let requests = [
  {
    id: 1,
    room_number: 'B-204',
    category: 'plumbing',
    description: 'Bathroom tap is leaking',
    contact_phone: '03001234567',
    priority: 'high',
    status: 'pending',
    created_at: '2026-11-20T09:00:00Z',
    owner: 'student',
  },
];

let nextId = 2;
let current = null;
let loginTries = 0;

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const fail = (status, message) => {
  throw new ApiError(status, message);
};
const clean = (u) => ({ id: u.id, username: u.username, role: u.role });

export async function mockRequest(method, path, body) {
  await wait(300);
  const route = method + ' ' + path;
  const parts = path.split('/');
  const reqId = parts[1] === 'requests' && parts[2] ? Number(parts[2]) : null;

  if (route === 'GET /health') {
    return { hostname: 'mock', ip: '127.0.0.1', database: true };
  }

  if (route === 'POST /auth/login') {
    loginTries += 1;
    if (loginTries > 5) {
      fail(429, 'Too many attempts. Please wait a minute and try again.');
    }
    const u = users.find(
      (x) => x.username === body.username && x.password === body.password
    );
    if (!u) fail(401, 'Invalid username or password.');
    loginTries = 0;
    current = u;
    return clean(u);
  }

  if (route === 'POST /auth/register') {
    if (users.some((x) => x.username === body.username)) {
      fail(400, 'Username already taken.');
    }
    const u = {
      id: users.length + 1,
      username: body.username,
      password: body.password,
      role: 'user',
    };
    users.push(u);
    return clean(u);
  }

  if (route === 'GET /auth/me') {
    if (!current) fail(401, 'Not logged in.');
    return clean(current);
  }

  if (!current) fail(401, 'Not logged in.');

  if (route === 'POST /auth/logout') {
    current = null;
    return {};
  }

  if (route === 'PUT /auth/password') {
    if (body.current_password !== current.password) {
      fail(400, 'Current password is incorrect.');
    }
    current.password = body.new_password;
    return {};
  }

  if (route === 'GET /requests') {
    return current.role === 'admin'
      ? requests
      : requests.filter((r) => r.owner === current.username);
  }

  if (route === 'POST /requests') {
    const r = {
      ...body,
      id: nextId++,
      status: 'pending',
      created_at: new Date().toISOString(),
      owner: current.username,
    };
    requests.push(r);
    return r;
  }

  if (reqId !== null) {
    if (current.role !== 'admin') fail(403, 'Admins only.');
    const r = requests.find((x) => x.id === reqId);
    if (!r) fail(404, 'Request not found.');
    if (method === 'PATCH') {
      r.status = body.status;
      return r;
    }
    if (method === 'DELETE') {
      requests = requests.filter((x) => x.id !== reqId);
      return {};
    }
  }

  fail(404, 'Not found.');
}