const express = require('express');
const fs = require('node:fs/promises');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
const { semantic } = require('./semantic-client');
const { renderCatalog } = require('../views/catalogo');
const { hashPassword, passwordMatches, validateUserDetails, validateUsername,
  validatePasswordConfirmation } = require('./auth-validation');

const app = express();
const root = path.resolve(__dirname, '..');
const imagesDirectory = path.join(root, 'public', 'images');
const sessions = new Map();
const userFields = ['username', 'nombre', 'apellidoPaterno', 'apellidoMaterno', 'diaNacimiento',
  'mesNacimiento', 'anioNacimiento', 'genero', 'correo', 'telefono'];
const route = (handler) => (req, res, next) => Promise.resolve(handler(req, res)).catch(next);
const fail = (message, status = 400) => { throw Object.assign(new Error(message), { status }); };
const query = (params) => new URLSearchParams(params).toString();

function sessionToken(req) {
  const match = /(?:^|;\s*)sonora_session=([^;]+)/.exec(req.headers.cookie || '');
  return match ? match[1] : null;
}

app.use(express.json({ limit: '8mb' }));
app.use((req, res, next) => {
  const token = sessionToken(req);
  const session = token && sessions.get(token);
  if (!session || session.expires <= Date.now()) {
    if (session) sessions.delete(token);
    return next();
  }
  semantic(`/credentials?${query({ id: session.id })}`).then((user) => {
    req.user = user;
    if (!user) sessions.delete(token);
    next();
  }).catch(next);
});

function requireAuth(req) {
  if (!req.user) fail('Debes iniciar sesión.', 401);
  return req.user;
}
function requireRole(req, role) {
  const user = requireAuth(req);
  if (user.rol !== role) fail('No tienes permisos para realizar esta acción.', 403);
  return user;
}

app.use(express.static(path.join(root, 'public')));
app.get('/catalogo', route(async (req, res) => {
  if (!req.user) return res.redirect('/login.html?returnTo=%2Fcatalogo');
  const user = requireRole(req, 'admin');
  const catalog = await semantic('/catalogo', { actor: user.id });
  res.type('html').send(renderCatalog(catalog));
}));
app.get('/semantic/conciertos.rdf', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  const response = await semantic('/model/rdf', { actor: user.id, raw: true });
  res.type('application/rdf+xml').send(Buffer.from(await response.arrayBuffer()));
}));

app.get('/api/auth/me', route(async (req, res) => {
  if (!req.user) return res.json(null);
  const [user] = await semantic(`/users?${query({ id: req.user.id })}`, { actor: req.user.id });
  res.json(user ? { ...user, perfilCompleto: !validateUserDetails(user) } : null);
}));
app.post('/api/auth/login', route(async (req, res) => {
  const { username, password } = req.body;
  if (typeof username !== 'string' || typeof password !== 'string' || !username || !password || password.length > 128) {
    fail('Usuario y contraseña son obligatorios.');
  }
  const user = await semantic(`/credentials?${query({ username })}`);
  if (!user || !passwordMatches(password, user.password)) fail('Usuario o contraseña incorrectos.', 401);
  const token = randomUUID();
  sessions.set(token, { id: user.id, expires: Date.now() + 12 * 3600000 });
  res.setHeader('Set-Cookie', `sonora_session=${token}; HttpOnly; Path=/; SameSite=Lax; Max-Age=43200${process.env.NODE_ENV === 'production' ? '; Secure' : ''}`);
  res.json({ username: user.username, rol: user.rol });
}));
app.post('/api/auth/logout', (req, res) => {
  sessions.delete(sessionToken(req));
  res.setHeader('Set-Cookie', 'sonora_session=; HttpOnly; Path=/; Max-Age=0; SameSite=Lax');
  res.status(204).end();
});

function userPayload(body, current = {}, role = current.rol) {
  const details = { ...current };
  for (const field of userFields) {
    if (body[field] !== undefined) details[field] = String(body[field]).trim();
  }
  const error = validateUsername(details.username) || validateUserDetails(details) ||
    validatePasswordConfirmation(body, !current.id);
  if (error) fail(error);
  const payload = Object.fromEntries(userFields.map((field) => [field, details[field]]));
  if (role) payload.rol = role;
  if (body.password) payload.password = hashPassword(String(body.password));
  return payload;
}
async function createUser(req, res, role) {
  if (role === 'admin') requireRole(req, 'admin');
  const created = await semantic('/users', { method: 'POST', body: userPayload(req.body, {}, role), actor: req.user?.id });
  res.status(201).json({ username: created.username, rol: created.rol });
}
app.post('/api/auth/register', route((req, res) => createUser(req, res, 'usuario')));
app.post('/api/auth/admins', route((req, res) => createUser(req, res, 'admin')));
app.put('/api/auth/profile', route(async (req, res) => {
  const actor = requireAuth(req);
  const [current] = await semantic(`/users?${query({ id: actor.id })}`, { actor: actor.id });
  res.json(await semantic(`/users/${encodeURIComponent(actor.id)}`, {
    method: 'PUT', actor: actor.id, body: userPayload(req.body, current),
  }));
}));
app.get('/api/admin/usuarios', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  res.json(await semantic(`/users?${query(req.query)}`, { actor: user.id }));
}));
app.get('/api/admin/usuarios/:id', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  const [found] = await semantic(`/users?${query({ id: req.params.id })}`, { actor: user.id });
  if (!found) fail('Usuario no encontrado.', 404);
  res.json(found);
}));
app.put('/api/admin/usuarios/:id', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  const [current] = await semantic(`/users?${query({ id: req.params.id })}`, { actor: user.id });
  if (!current) fail('Usuario no encontrado.', 404);
  res.json(await semantic(`/users/${encodeURIComponent(req.params.id)}`, { method: 'PUT', actor: user.id,
    body: userPayload(req.body, current, req.body.rol || current.rol) }));
}));
app.delete('/api/admin/usuarios/:id', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  await semantic(`/users/${encodeURIComponent(req.params.id)}`, { method: 'DELETE', actor: user.id });
  for (const [token, session] of sessions) if (session.id === req.params.id) sessions.delete(token);
  res.status(204).end();
}));

async function saveUploadedImage(imageData) {
  const match = String(imageData).match(/^data:(image\/(?:jpeg|png|gif|webp));base64,([A-Za-z0-9+/=]+)$/);
  if (!match) fail('La imagen debe ser JPG, PNG, GIF o WEBP.');
  const bytes = Buffer.from(match[2], 'base64');
  if (bytes.length > 6 * 1024 * 1024) fail('La imagen no puede superar 6 MB.');
  const name = `${randomUUID()}.${match[1].split('/')[1].replace('jpeg', 'jpg')}`;
  await fs.mkdir(imagesDirectory, { recursive: true });
  await fs.writeFile(path.join(imagesDirectory, name), bytes);
  return `/images/${name}`;
}
app.get('/api/imagenes', route(async (req, res) => {
  const allowed = new Set(['.jpg', '.jpeg', '.jfif', '.png', '.gif', '.webp', '.svg']);
  const files = await fs.readdir(imagesDirectory, { withFileTypes: true });
  res.json(files.filter((f) => f.isFile() && allowed.has(path.extname(f.name).toLowerCase()))
    .map((f) => ({ nombre: f.name, ruta: `/images/${encodeURIComponent(f.name)}` })));
}));
app.get('/api/reportes/conciertos/:id', route(async (req, res) => {
  const user = requireRole(req, 'admin');
  res.json(await semantic(`/reports/${encodeURIComponent(req.params.id)}`, { actor: user.id }));
}));
app.get('/api/conciertos', route(async (req, res) => res.json(await semantic(`/conciertos?${query(req.query)}`))));
app.get('/api/conciertos/:id', route(async (req, res) => res.json(await semantic(`/conciertos/${encodeURIComponent(req.params.id)}`))));
app.get('/api/compras', route(async (req, res) => {
  const user = requireAuth(req);
  res.json(await semantic(`/compras?${query(req.query)}`, { actor: user.id }));
}));
app.get('/api/compras/:id', route(async (req, res) => {
  const user = requireAuth(req);
  const [purchase] = await semantic(`/compras?${query({ id: req.params.id })}`, { actor: user.id });
  if (!purchase) fail('Compra no encontrada.', 404);
  res.json(purchase);
}));

for (const resource of ['conciertos', 'compras']) {
  for (const method of ['post', 'put']) {
    app[method](`/api/${resource}${method === 'put' ? '/:id' : ''}`, route(async (req, res) => {
      const user = resource === 'conciertos' ? requireRole(req, 'admin') : requireAuth(req);
      const body = resource === 'compras'
        ? { conciertoId: req.body.conciertoId, tipoBoleto: req.body.tipoBoleto, cantidad: req.body.cantidad }
        : { ...req.body };
      let uploaded;
      if (resource === 'conciertos') {
        if (body.imagenData) uploaded = body.imagen = await saveUploadedImage(body.imagenData);
        delete body.imagenData;
      }
      try {
        const saved = await semantic(`/${resource}${req.params.id ? '/' + encodeURIComponent(req.params.id) : ''}`,
          { method: method.toUpperCase(), body, actor: user.id });
        res.status(method === 'post' ? 201 : 200).json(saved);
      } catch (error) {
        if (uploaded) await fs.unlink(path.join(imagesDirectory, path.basename(uploaded))).catch(() => {});
        throw error;
      }
    }));
  }
  app.delete(`/api/${resource}/:id`, route(async (req, res) => {
    const user = resource === 'conciertos' ? requireRole(req, 'admin') : requireAuth(req);
    await semantic(`/${resource}/${encodeURIComponent(req.params.id)}`, { method: 'DELETE', actor: user.id });
    res.status(204).end();
  }));
}
app.use('/api', (req, res) => res.status(404).json({ error: 'Recurso no encontrado.' }));
app.use((error, req, res, next) => {
  const status = error.status || (error.type === 'entity.parse.failed' ? 400 : 500);
  if (status >= 500) console.error(error.message);
  res.status(status).json({ error: status < 500 ? error.message : 'No fue posible procesar la solicitud.' });
});
module.exports = { app, semantic };
