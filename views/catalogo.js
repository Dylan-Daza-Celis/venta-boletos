function escapeHtml(value) {
  return String(value ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

function renderConcert(concert, announced) {
  const image = concert.imagen
    ? `<img class="concert-image" src="${escapeHtml(concert.imagen)}" alt="Imagen de ${escapeHtml(concert.nombre)}">`
    : '<div class="concert-placeholder">SONORA</div>';
  const information = announced
    ? `<p>Fecha: ${escapeHtml(concert.fecha)}</p>`
    : `<p>Lugar: ${escapeHtml(concert.lugar)}<br>Fecha y hora: ${escapeHtml(concert.fecha)} · ${escapeHtml(concert.hora)}</p>
       ${concert.boletos.map(ticket => `<div class="ticket"><strong>${escapeHtml(ticket.tipo)}</strong> · $${Number(ticket.precio).toFixed(2)} · ${Number(ticket.disponibles)} disponibles</div>`).join('')}`;
  return `<article class="concert">${image}<div class="concert-content"><h3>${escapeHtml(concert.nombre)}</h3>
    <p><strong>${escapeHtml(concert.artista)}</strong></p>${information}</div></article>`;
}

function renderCatalog({ actuales, proximos, compras }) {
  const purchaseCards = compras.map(purchase => `<article class="purchase">
    <h3>${escapeHtml(purchase.nombreComprador)}</h3>
    <p><strong>Zona:</strong> ${escapeHtml(purchase.tipoBoleto)} · ${Number(purchase.cantidad)} boleto(s)</p>
    <p><strong>Correo:</strong> ${escapeHtml(purchase.correo)}<br><strong>Teléfono:</strong> ${escapeHtml(purchase.telefono)}</p>
    </article>`).join('');
  return `<!doctype html><html lang="es"><head><meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1"><title>Sonora | Catálogo de conciertos</title>
    <link rel="stylesheet" href="/catalogo.css"></head><body>
    <header><div class="eyebrow">SONORA</div><h1>Catálogo de conciertos</h1>
    <p class="muted">Conciertos, categorías de boletos y compras registradas.</p>
    <a class="catalog-link" href="/" title="Regresar a la página principal" aria-label="Regresar a la página principal">&#8592;</a></header>
    <main><h2>Eventos actuales</h2><div class="grid">${actuales.map(item => renderConcert(item, false)).join('') || '<p class="muted">Aún no hay eventos actuales.</p>'}</div>
    <h2>Próximamente</h2><div class="grid">${proximos.map(item => renderConcert(item, true)).join('') || '<p class="muted">Aún no hay eventos próximos.</p>'}</div>
    <h2>Compras registradas</h2><p class="count">${compras.length} compra(s)</p><div class="grid">${purchaseCards || '<p class="muted">Todavía no hay compras registradas.</p>'}</div>
    </main></body></html>`;
}

module.exports = { renderCatalog };
