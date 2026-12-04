const base = new URL(process.env.SEMANTIC_URL || `http://127.0.0.1:${process.env.SEMANTIC_PORT || 8001}`);
if (!['127.0.0.1', 'localhost', '[::1]'].includes(base.hostname)) {
  throw new Error('El servicio semántico debe usar localhost.');
}
if (!process.env.SEMANTIC_TOKEN || process.env.SEMANTIC_TOKEN.length < 24) {
  throw new Error('Inicia ambos servicios con npm start o configura SEMANTIC_TOKEN.');
}

async function semantic(route, { method = 'GET', body, actor, raw = false } = {}) {
  let response;
  try {
    response = await fetch(new URL(route, base), {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Sonora-Token': process.env.SEMANTIC_TOKEN,
        ...(actor ? { 'X-Sonora-Actor': actor } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(120000),
    });
  } catch (cause) {
    throw Object.assign(new Error('El servicio semántico no está disponible.'), { status: 503, cause });
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Object.assign(new Error(data.error || 'No se pudo completar la operación semántica.'), { status: response.status });
  }
  if (raw) return response;
  return response.status === 204 ? null : response.json();
}

module.exports = { semantic };
