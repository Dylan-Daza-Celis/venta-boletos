# Sonora · Web Semántica

Sonora conserva su interfaz, catálogo, sesiones, perfiles, administración e imágenes. La Web Semántica funciona internamente: Express atiende las pantallas originales y FastAPI administra RDF, SPARQL y el razonamiento automático OWL 2 RL + RDFS. No hay pantallas académicas, consola ni controles de razonamiento en la aplicación. La referencia visual es el commit `aa05c288999a029637cc894fed828f24515aed1c`.

## Instalación y ejecución

Requiere Node.js 18.17 o superior y Python 3.11 o superior. Ejecuta los comandos desde la raíz del repositorio en Windows 11 o Linux:

```sh
npm run setup
```

El instalador ejecuta `npm ci`, crea `.venv` e instala `requirements.lock.txt`. Si Python tiene otro nombre, configura la variable `PYTHON` antes de ejecutar el instalador.

En esta copia los datos ya están migrados. Para iniciar:

```sh
npm start
```

El XML histórico fue retirado de `data/` después de verificar todos sus hechos y se conserva en `.private/xml-archive/`. La aplicación utiliza únicamente `data/knowledge.ttl` unido a `semantic/sonora.owl`.

El migrador permanece como herramienta independiente para una instalación que todavía tenga datos heredados. Exige indicar explícitamente la fuente y no se ejecuta al iniciar:

```sh
npm run migrate -- --source RUTA_DEL_XML_HISTORICO --output data/knowledge.ttl
```

Para **un clon limpio con datos sintéticos**:

```sh
npm run init:demo
npm run init:admin
npm start
```

`init:admin` pide el nombre y una contraseña de al menos 12 caracteres sin mostrarla. Solo crea el primer administrador y no utiliza credenciales predeterminadas. Completa su perfil desde la aplicación; los siguientes administradores se registran desde una sesión autorizada. En una base migrada se conservan las cuentas y los hashes scrypt existentes.

Aplicación: **http://localhost:3000/**. El catálogo original permanece en **http://localhost:3000/catalogo**, con sesión de administrador. El acceso original a **/semantic/conciertos.rdf** entrega el modelo canónico y hechos públicos autorizados; mantiene el mismo permiso administrativo.

`npm start` crea una clave interna efímera cuando no está configurada, inicia Python en `127.0.0.1:8001`, espera su health check autenticado y después inicia Express. Ctrl+C cierra ambos servicios. No inicializa ni sobrescribe datos. Puedes copiar `.env.example` a `.env` para configurar puertos, rutas o una clave interna persistente. Nunca publiques `.env`.

## Verificación

```sh
npm test
npm run test:integration
npm run ontology
```

`npm run ontology` lee `semantic/sonora.owl` sin sobrescribirlo y genera `semantic/conciertos.rdf` con el esquema completo y ejemplos sintéticos. Tanto ese documento como el recurso RDF autorizado utilizan las ocho secciones RDF/XML y comprueban su equivalencia semántica con RDFLib. El archivo académico no se carga como almacenamiento de Sonora.

Las pruebas modifican únicamente bases temporales. Una comprobación histórica compara el respaldo privado del XML con el RDF sin escribir la base activa. La prueba de independencia copia el código y los datos a un entorno aislado, retira el XML y reinicia ambos servicios después de cada escritura. La evaluación ontológica permanece exclusivamente en pruebas y herramientas CLI.

La prueba de navegador es opcional en un clon limpio. Para ejecutarla con Chrome o Edge instalado:

```sh
node scripts/python.js -m pip install -r requirements-dev.txt
npm test -- tests/test_browser.py
```

La validación definitiva de independencia del XML se registra en [Implementación 04](docs/implementacion-04.md). La [Implementación 03](docs/implementacion-03.md) documenta la integración nativa y la comparación visual. Las evidencias de la iteración 02 se conservan como antecedentes históricos.

La [Implementación 05](docs/implementacion-05.md) documenta la organización RDF/XML, los conteos y la validación de la entrega académica y del recurso público actualizado.

Para regenerar evidencias académicas fuera de la interfaz, detén la aplicación y ejecuta:

```sh
node scripts/python.js scripts/collect_evidence.py
```

## Arquitectura y archivos

```mermaid
flowchart LR
  UI[HTML / CSS / JavaScript Sonora] --> E[Express :3000\nSesiones y validación de formularios]
  E -->|localhost + token interno| P[FastAPI :8001\nRepositorio SPARQL y transacciones]
  T[semantic/sonora.owl · TBox] --> P
  A[data/knowledge.ttl · ABox privada] <--> P
  P --> R[RDFLib + owlrl\nCierre OWL 2 RL + RDFS]
  R --> Q[Grafo inferido en memoria]
  Q --> P
```

- `server.js`, `src/app.js`: rutas REST existentes, sesiones y gestión de imágenes.
- `src/semantic-client.js`: cliente del servicio interno autenticado.
- `semantic/sonora.owl`: modelo canónico RDF/XML, compatible sintácticamente con Protégé.
- `semantic/conciertos.rdf`: entrega RDF/XML con la ontología completa y diez individuos sintéticos; generada desde el esquema canónico y recursos de evaluación.
- `semantic/service/`: persistencia RDF, transacciones, razonador automático, validación y consultas operativas.
- `semantic/evaluation/`: recursos académicos exclusivos para desarrolladores, CLI y pruebas; no se importan en el servicio web.
- `semantic/queries/`: consultas operativas y preguntas de competencia en archivos `.rq`.
- `scripts/`: instalación, arranque, migración, inicialización y generación de evidencias.
- `data/seed/demo.ttl`: datos públicos sintéticos sin contraseñas.
- `views/catalogo.js` y `public/catalogo.css`: catálogo HTML con la presentación original, alimentado por SPARQL.
- `tests/`: validación ontológica, migración, inferencia, consultas, integridad y API completa.

La documentación detallada está en [Implementación 04](docs/implementacion-04.md), [Implementación 03](docs/implementacion-03.md), [diseño ontológico](docs/diseno-ontologico.md), [arquitectura](docs/arquitectura-semantica.md), [migración](docs/migracion.md), [preguntas de competencia](docs/preguntas-competencia.md) y [Protégé](docs/protege.md).

## Datos privados y limitaciones

`data/knowledge.ttl`, el XML original, respaldos, `.env`, logs, instalaciones y temporales están excluidos de Git. Express sirve los recursos públicos y las rutas originales autorizadas. El recurso RDF aplica una lista positiva de entidades y propiedades; no incluye cuentas, credenciales ni compras privadas. Los roles administrativos se comprueban sobre hechos explícitos, sin inferencia. Las proyecciones anónimas de evaluación solo se crean al ejecutar las herramientas de desarrollo.

El historial anterior del repositorio contenía información privada y dependencias. Esta implementación retira esos archivos del seguimiento nuevo y conserva la instalación local; **no reescribe el historial remoto**. Es necesario revisar la exposición anterior y rotar las credenciales afectadas.

OWL funciona bajo mundo abierto y no reemplaza las validaciones cerradas de inventario, referencias o formularios. OWL-RL cubre un perfil de OWL 2; no es un razonador completo de OWL 2 DL. Se ejecuta un único proceso escritor y se persisten solo los hechos explícitos, mediante reemplazo atómico. Cada modificación recalcula las inferencias; el costo crece con el grafo.

Los ingresos se calculan con **precios actuales**, conservando el comportamiento anterior: no se inventan precios históricos. La validación visual en Protégé y la ejecución en Linux permanecen pendientes. No se modificaron datos reales ni se añadieron individuos ficticios a la base activa.
