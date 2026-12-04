# Implementación 05 · Organización del modelo RDF/RDFS

Referencia: `e9d1868841ed6a921a9aca9b3ea06c97a61dc536` (implementación 04). Esta entrega se limita a organizar, generar y validar los documentos RDF/XML. Conserva las pantallas, contratos JSON, permisos, SPARQL, razonador OWL-RL y persistencia operativa.

## Generación y fuente canónica

`semantic/sonora.owl` sigue siendo la única ontología canónica y no se modificó. El generador `scripts/build_ontology.py` ahora la lee directamente; se retiró la repetición de sus declaraciones en código Python. El comando existente:

```powershell
npm run ontology
```

genera únicamente `semantic/conciertos.rdf`, uniendo los 356 hechos del esquema con los 64 hechos sintéticos de `semantic/evaluation/academic_data.py`. Estos ejemplos reutilizan los conciertos públicos de `data/seed/demo.ttl` y añaden tres cuentas sintéticas sin credenciales ni contactos y una compra con relaciones válidas. No se leen ni modifican datos operativos para construir la entrega.

`data/knowledge.ttl` permanece como persistencia de los hechos explícitos. Sonora no importa el RDF académico ni sus individuos al arrancar, consultar, razonar o guardar cambios.

## Organización común del RDF/XML

`semantic/service/rdf_document.py` aplica el mismo serializador a la entrega estática y a la ruta administrativa existente `/semantic/conciertos.rdf`. El documento contiene, en este orden, comentarios XML para:

1. Declaración de namespaces.
2. Declaración de la ontología.
3. Clases.
4. Jerarquías de clases.
5. Propiedades de objeto.
6. Propiedades de datos.
7. Axiomas y restricciones OWL.
8. Instancias agrupadas por clase.

El namespace se mantiene en `http://sonora.local/conciertos#`. Se utiliza `xml:base` para que referencias como `rdf:about="#concierto_demo"` y `rdf:resource="#artista_demo"` resuelvan a las IRIs originales. Las etiquetas tipadas expresan las clases, propiedades e individuos; los tipos explícitos adicionales siguen apareciendo como `rdf:type`. Los literales conservan `rdf:datatype` o `xml:lang` según corresponda.

Los nodos anónimos de restricciones y listas OWL conservan sus relaciones compartidas mediante `rdf:nodeID`, con etiquetas estables. `rdf:Description` se utiliza para referencias de jerarquías o axiomas separados de su declaración y para nodos de listas que carecen de tipo explícito; así no se inventan tipos ni se repiten declaraciones para completar la presentación. No se materializan inferencias.

## Conteos comprobados

El esquema contiene **11 clases nombradas**, una expresión de clase OWL anónima, **10 propiedades de objeto**, **31 propiedades de datos** y **356 tripletas**.

| Clase | Individuos explícitos académicos | Individuos explícitos públicos reales |
| --- | ---: | ---: |
| Artista | 1 | 12 |
| Recinto | 1 | 6 |
| Concierto | 2 | 13 |
| Boleto | 2 | 34 |
| Usuario | 1 | 0 |
| Cliente | 1 | 0 |
| Administrador | 1 | 0 |
| Compra | 1 | 0 |
| Persona | 0 | 0 |
| Evento | 0 | 0 |
| ConciertoAnunciado | 0 | 0 |
| **Total de individuos distintos** | **10** | **65** |

Los ceros de Persona, Evento y ConciertoAnunciado corresponden a tipos explícitos: sus clasificaciones se obtienen mediante razonamiento y no se insertan artificialmente en los documentos. El ejemplo de Cliente también se clasifica como Usuario y Persona al ejecutar OWL-RL, sin añadir esos tipos a su representación explícita.

| Documento | Esquema | Hechos de individuos | Tripletas totales |
| --- | ---: | ---: | ---: |
| `semantic/conciertos.rdf` académico | 356 | 64 | **420** |
| Proyección pública de la base local inspeccionada | 356 | 464 | **820** |

El segundo conteo es una lectura de la base activa durante esta entrega; puede variar con las operaciones normales de Sonora. No corresponde al contenido sintético del archivo estático.

## Recurso autorizado y privacidad

`public_model.rdf_model()` conserva exactamente la unión del esquema con la proyección de `semantic/queries/publico.rq`. `public_model.rdf_document()` aplica la organización legible sin alterar esa selección. El endpoint interno y la ruta Express mantienen sus permisos y el tipo `application/rdf+xml`.

La exportación dinámica usa el snapshot explícito actual, de modo que una edición de concierto aparece en la siguiente descarga. No incluye cuentas o compras reales, contraseñas, hashes, correos o teléfonos. Los nombres de propiedades privadas pueden aparecer como declaraciones del esquema, sin sus valores. El archivo académico tampoco contiene credenciales ni contactos; sus cuentas y compra son exclusivamente sintéticas.

## Equivalencia semántica

Cada documento generado se vuelve a analizar como RDF/XML mediante RDFLib y se compara con el grafo de entrada usando `rdflib.compare.isomorphic`. La comprobación preserva las estructuras anónimas de OWL y no depende del orden textual o de las etiquetas de nodos anónimos.

Las pruebas comprueban:

- Isomorfismo de la entrega con la unión de la ontología canónica y los datos académicos esperados.
- Isomorfismo del esquema extraído con la ontología completa, incluidos los axiomas y listas OWL.
- Isomorfismo de la respuesta HTTP autorizada con la unión del esquema y la proyección pública esperada.
- Clases, propiedades, instancias, referencias válidas, tipos de literales y agrupación por secciones.
- Conservación de referencias compartidas, texto con caracteres XML y etiquetas de idioma.
- Generación determinista y conservación de la ontología y de la base operativa.
- Actualización de la descarga después de editar datos y ausencia de valores privados.

## Fragmento del mismo archivo

Fragmento abreviado de `semantic/conciertos.rdf`; las declaraciones de namespaces y el resto de propiedades se omiten aquí para facilitar la lectura:

```xml
<!-- 3. Clases -->
<rdfs:Class rdf:about="#Concierto">
  <rdf:type rdf:resource="http://www.w3.org/2002/07/owl#Class" />
  <rdfs:label xml:lang="es">Concierto</rdfs:label>
</rdfs:Class>
<!-- 5. Propiedades de objeto -->
<owl:ObjectProperty rdf:about="#esInterpretadoPor">
  <rdfs:domain rdf:resource="#Concierto" />
  <rdfs:range rdf:resource="#Artista" />
</owl:ObjectProperty>
<!-- 8. Instancias agrupadas por clase -->
<Concierto rdf:about="#concierto_demo">
  <esInterpretadoPor rdf:resource="#artista_demo" />
  <seRealizaEn rdf:resource="#recinto_demo" />
</Concierto>
```

## Archivos de la entrega

| Archivo | Cambio |
| --- | --- |
| `scripts/build_ontology.py` | Lee el esquema canónico y genera únicamente la entrega RDF completa |
| `semantic/conciertos.rdf` | Esquema y diez individuos sintéticos en ocho secciones |
| `semantic/service/rdf_document.py` | Serializador compartido y validación de isomorfismo |
| `semantic/evaluation/academic_data.py` | Ejemplos sintéticos exclusivos de la entrega |
| `semantic/service/public_model.py` | Produce el documento ordenado desde la proyección existente |
| `semantic/service/main.py` | Aplica esa representación en la ruta RDF interna existente |
| `tests/test_ontology.py`, `tests/test_rdf_document.py` | Comprueban el modelo completo, los axiomas, tipos, privacidad y equivalencia |
| `tests/test_api.py`, `tests/test_browser.py` | Verifican la descarga actualizada y el enlace Relaciones RDF |
| README, arquitectura, Protégé y este informe | Documentan la generación y distinguen la entrega de la base activa |

No se modificaron la interfaz, el catálogo, las consultas SPARQL, el razonador ni `GraphStore`.

## Pruebas y evidencia

Pruebas de generación y ontología:

```powershell
npm test -- tests/test_ontology.py tests/test_rdf_document.py --basetemp=.private/implementation05/pytest-rdf-final --tb=short --junitxml=.private/implementation05/rdf-results.xml
```

Resultado: **7 passed in 7.26s**.

Regresión completa:

```powershell
npm test -- --basetemp=.private/implementation05/pytest-all --tb=short --junitxml=.private/implementation05/all-results.xml
```

Resultado: **52 passed in 551.47s (0:09:11)**, cero fallos, errores u omisiones. Incluye las siete pruebas anteriores; no se suman dos veces al total.

Chrome verificó la página principal, búsqueda, catálogo y el clic en **Relaciones RDF**, con respuesta HTTP 200 y documento RDF/XML analizable. La API comprobó isomorfismo de la descarga y su actualización tras editar un concierto. Las pruebas existentes de inferencias y caché del cierre confirmaron que SPARQL y el razonador automático siguen funcionando. La regresión de independencia del XML volvió a comprobar las diez escrituras con once arranques de ambos servicios, usando exclusivamente una copia aislada.

Los SHA-256 de `semantic/sonora.owl` y `data/knowledge.ttl` coinciden con los registrados antes de las pruebas. Los informes detallados (`rdf-results.xml`, `all-results.xml`, `model-verification.json`, `final-verification.json`) y hashes de conservación se guardan en `.private/implementation05/`, excluido de Git.

El arranque continúa siendo `npm start`. El generador académico no es un paso necesario para arrancar. No se realizó una evaluación visual en Protégé/HermiT; se mantienen su procedimiento y las comprobaciones automatizadas de RDFLib/OWL-RL.

Si una instancia anterior de Sonora sigue abierta, reinicia sus servicios para que la descarga utilice el nuevo serializador. Las comprobaciones HTTP y de navegador de esta entrega utilizaron procesos nuevos y datos temporales; no se cerraron servicios ajenos a las pruebas.

Commit solicitado: `Implementacion 05 - RDF completo con clases propiedades e instancias`. Rama `master`; sin push automático.
