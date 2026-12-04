import os
import shutil
from pathlib import Path
import pytest
from rdflib import Graph
from semantic.service.vocabulary import ROOT
from .conftest import TEST_PASSWORD
from .test_api import running_app


@pytest.mark.integration
def test_original_browser_catalog_search_admin_editor_and_purchase_flow(running_app):
    playwright = pytest.importorskip("playwright.sync_api", reason="Instala requirements-dev.txt para la prueba visual.")
    executable = os.getenv("SONORA_BROWSER")
    if not executable:
        if os.name == "nt":
            options = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                       r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]
            executable = next((p for p in options if Path(p).exists()), None)
        else:
            executable = shutil.which("chromium") or shutil.which("google-chrome")
    if not executable:
        pytest.skip("No hay Chrome/Chromium/Edge instalado para la prueba visual opcional.")
    client, _, _, _ = running_app
    base_url = str(client.base_url).rstrip('/') + '/'
    with playwright.sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=executable, headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: requests.append(request.url))
        page.goto(base_url + "login.html")
        page.locator('#login-form [name="username"]').fill("admin")
        page.locator('#login-form [name="password"]').fill(TEST_PASSWORD)
        page.locator('#login-form button:not([type="button"])').click()
        page.wait_for_url(base_url, timeout=30000)
        playwright.expect(page.locator('#search-status')).to_contain_text('2 concierto', timeout=30000)
        page.locator('#concert-search').fill("Noches")
        page.get_by_role('button', name='Buscar', exact=True).click()
        playwright.expect(page.locator('#search-status')).to_contain_text('1 concierto')
        playwright.expect(page.locator('.concert-card')).to_have_count(1)
        assert any('/api/conciertos?' in url and 'q=Noches' in url for url in requests)
        assert page.locator('#semantic-search, #search-title, a[href*="semantica"]').count() == 0
        with page.context.expect_event('response', predicate=lambda response: response.url.endswith('/semantic/conciertos.rdf')) as rdf_response:
            page.get_by_role('link', name='Relaciones RDF', exact=True).click()
        assert rdf_response.value.status == 200
        exported = page.request.get(base_url + 'semantic/conciertos.rdf')
        assert exported.status == 200
        assert len(Graph().parse(data=exported.text(), format='xml')) > 356
        for popup in page.context.pages:
            if popup != page:
                popup.close()
        page.locator('#user-search').fill('otro')
        playwright.expect(page.locator('#users-table')).to_contain_text('otro')
        playwright.expect(page.locator('#users-table tbody tr')).to_have_count(1)
        page.get_by_role('button', name='Modificar evento').click()
        playwright.expect(page.locator('#event-modal')).to_be_visible()
        assert page.locator('.ticket-row').first.get_attribute('data-ticket-id') == 'demo'
        page.locator('#event-modal').get_by_role('button', name='Guardar cambios').click()
        playwright.expect(page.locator('#event-modal')).to_be_hidden(timeout=30000)
        page.screenshot(path=str(ROOT / '.private' / 'implementation03' / 'sonora-desktop.png'), full_page=True)
        page.get_by_role('link', name='Catálogo', exact=True).click()
        page.wait_for_url(base_url + 'catalogo')
        playwright.expect(page.get_by_role('heading', name='Catálogo de conciertos')).to_be_visible()
        playwright.expect(page.get_by_role('heading', name='Compras registradas')).to_be_visible()
        assert 'SPARQL' not in page.locator('body').inner_text()
        page.screenshot(path=str(ROOT / '.private' / 'implementation03' / 'catalogo-desktop.png'), full_page=True)
        page.set_viewport_size({"width": 375, "height": 812})
        page.screenshot(path=str(ROOT / '.private' / 'implementation03' / 'catalogo-mobile.png'), full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.set_viewport_size({"width": 1280, "height": 900})
        page.goto(base_url)
        playwright.expect(page.locator('#search-status')).to_contain_text('2 concierto', timeout=30000)
        page.get_by_role('button', name='Cerrar sesión').click()
        page.wait_for_url('**/login.html')
        page.locator('#login-form [name="username"]').fill('cliente')
        page.locator('#login-form [name="password"]').fill(TEST_PASSWORD)
        page.locator('#login-form button:not([type="button"])').click()
        page.wait_for_url(base_url)
        playwright.expect(page.locator('#search-status')).to_contain_text('2 concierto', timeout=30000)
        playwright.expect(page.locator('#catalog-link')).to_be_hidden()
        page.get_by_role('button', name='Comprar boleto', exact=True).click()
        playwright.expect(page.locator('#purchase-modal')).to_be_visible()
        page.locator('#ticket-select').select_option('General')
        page.locator('#ticket-quantity').fill('2')
        page.locator('#purchase-submit').click()
        playwright.expect(page.locator('#purchases')).to_contain_text('2 boleto(s)', timeout=30000)
        page.locator('#purchase-event-filter').select_option('demo')
        playwright.expect(page.locator('#purchases .purchase')).to_have_count(1)
        page.get_by_role('button', name='Modificar compra').click()
        playwright.expect(page.locator('#purchase-modal')).to_be_visible()
        page.locator('#ticket-quantity').fill('3')
        page.locator('#purchase-submit').click()
        playwright.expect(page.locator('#purchases')).to_contain_text('3 boleto(s)', timeout=30000)
        assert client.get('/api/conciertos/demo').json()['boletos'][0]['disponibles'] == 47
        page.once('dialog', lambda dialog: dialog.accept())
        page.get_by_role('button', name='Cancelar compra').click()
        playwright.expect(page.locator('#purchases')).to_contain_text('No hay compras', timeout=30000)
        assert client.get('/api/conciertos/demo').json()['boletos'][0]['disponibles'] == 50
        assert errors == []
        browser.close()
