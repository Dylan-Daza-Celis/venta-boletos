# Preguntas de competencia

Resultados obtenidos sobre la proyección académica local sanitizada. PC05 usa la fecha real de ejecución; PC06 usa presupuesto 1000. Los filtros opcionales restantes quedan abiertos.

## PC01 · ¿Qué conciertos existen en el sistema?

Conceptos: Concierto. Propiedades: nombre.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre WHERE { ?concierto a s:Concierto; s:nombre ?nombre } ORDER BY ?nombre
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 10.046 ms. Razonamiento requerido: no.

## PC02 · ¿Qué eventos están relacionados con un artista?

Conceptos: Evento, Artista. Propiedades: tieneParticipante, nombre.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?evento ?nombre ?artista WHERE {
 ?evento a s:Evento; s:nombre ?nombre; s:tieneParticipante/s:nombre ?artista.
 FILTER(!BOUND(?artist) || CONTAINS(LCASE(?artista), LCASE(?artist)))
} ORDER BY ?nombre
```

Resultado real: **13 filas** con razonamiento; **0** sin razonamiento. Tiempo: 30.443 ms. Razonamiento requerido: sí.

## PC03 · ¿Qué conciertos se realizan en un recinto?

Conceptos: Concierto, Recinto. Propiedades: seRealizaEn, nombre.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre ?recinto WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:seRealizaEn/s:nombre ?recinto.
 FILTER(!BOUND(?venue) || CONTAINS(LCASE(?recinto), LCASE(?venue)))
} ORDER BY ?nombre
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 33.811 ms. Razonamiento requerido: no.

## PC04 · ¿Qué conciertos están dentro de un intervalo de fechas?

Conceptos: Concierto. Propiedades: fecha.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre ?fecha WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:fecha ?fecha.
 FILTER((!BOUND(?dateFrom) || ?fecha >= ?dateFrom) && (!BOUND(?dateTo) || ?fecha <= ?dateTo))
} ORDER BY ?fecha
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 33.996 ms. Razonamiento requerido: no.

## PC05 · ¿Qué categorías tienen disponibilidad para comprar?

Conceptos: Concierto, Boleto. Propiedades: disponibles, inicio, proximamente.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre ?tipo ?precio ?disponibles WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:tieneBoleto ?boleto; s:proximamente false; s:inicio ?inicio.
 ?boleto s:tipo ?tipo; s:precio ?precio; s:disponibles ?disponibles.
 FILTER(?disponibles > 0 && ?inicio > ?now)
} ORDER BY ?precio
```

Resultado real: **9 filas** con razonamiento; **9** sin razonamiento. Tiempo: 31.258 ms. Razonamiento requerido: no.

## PC06 · ¿Qué boletos cumplen un presupuesto máximo?

Conceptos: Boleto. Propiedades: precio.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre ?tipo ?precio WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:tieneBoleto ?boleto.
 ?boleto s:tipo ?tipo; s:precio ?precio.
 FILTER(?precio <= ?budget)
} ORDER BY ?precio
```

Resultado real: **11 filas** con razonamiento; **11** sin razonamiento. Tiempo: 25.432 ms. Razonamiento requerido: no.

## PC07 · ¿Qué conciertos están anunciados?

Conceptos: ConciertoAnunciado. Propiedades: proximamente.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre WHERE { ?concierto a s:ConciertoAnunciado; s:nombre ?nombre } ORDER BY ?nombre
```

Resultado real: **2 filas** con razonamiento; **0** sin razonamiento. Tiempo: 6.803 ms. Razonamiento requerido: sí.

## PC08 · ¿Cuántos boletos se han vendido por concierto?

Conceptos: Concierto, Compra. Propiedades: cantidad, correspondeAConcierto.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT ?concierto ?nombre (SUM(COALESCE(?cantidad,0)) AS ?vendidos) WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre.
 OPTIONAL { ?compra a s:Compra; s:correspondeAConcierto ?concierto; s:cantidad ?cantidad }
} GROUP BY ?concierto ?nombre ORDER BY DESC(?vendidos)
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 45.471 ms. Razonamiento requerido: no.

## PC09 · ¿Cuáles son los ingresos por concierto a precios actuales?

Conceptos: Concierto, Compra, Boleto. Propiedades: cantidad, precio.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT ?concierto ?nombre (SUM(COALESCE(?cantidad,0) * ?precio) AS ?ingresos) WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:tieneBoleto ?boleto.
 ?boleto s:precio ?precio.
 OPTIONAL { ?compra a s:Compra; s:adquiereBoleto ?boleto; s:cantidad ?cantidad }
} GROUP BY ?concierto ?nombre ORDER BY DESC(?ingresos)
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 75.108 ms. Razonamiento requerido: no.

## PC10 · ¿Qué compras ha realizado un cliente anonimizado?

Conceptos: Usuario, Compra. Propiedades: realizaCompra.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?cliente ?compra ?concierto ?cantidad WHERE {
 ?cliente a s:Usuario; s:realizaCompra ?compra.
 ?compra s:correspondeAConcierto ?concierto; s:cantidad ?cantidad.
 FILTER(!BOUND(?buyer) || ?cliente = ?buyer)
} ORDER BY ?cliente ?compra
```

Resultado real: **33 filas** con razonamiento; **0** sin razonamiento. Tiempo: 28.056 ms. Razonamiento requerido: sí.

## PC11 · ¿Qué individuos pertenecen a Persona por inferencia?

Conceptos: Persona, Usuario. Propiedades: rdf:type.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?persona WHERE { ?persona a s:Persona } ORDER BY ?persona
```

Resultado real: **21 filas** con razonamiento; **0** sin razonamiento. Tiempo: 8.366 ms. Razonamiento requerido: sí.

## PC12 · ¿Qué boletos pertenecen a un concierto por la inversa?

Conceptos: Concierto, Boleto. Propiedades: perteneceAConcierto.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?boleto ?concierto ?tipo WHERE { ?boleto a s:Boleto; s:perteneceAConcierto ?concierto; s:tipo ?tipo } ORDER BY ?concierto ?tipo
```

Resultado real: **34 filas** con razonamiento; **0** sin razonamiento. Tiempo: 14.093 ms. Razonamiento requerido: sí.

## PC13 · ¿Qué conciertos pertenecen a Evento sin declaración explícita?

Conceptos: Evento, Concierto. Propiedades: rdf:type.

Esperado: Resultados del grafo académico; los tipos y relaciones deducidos requieren el cierre OWL-RL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?evento ?nombre WHERE { ?evento a s:Evento; s:nombre ?nombre } ORDER BY ?nombre
```

Resultado real: **13 filas** con razonamiento; **0** sin razonamiento. Tiempo: 8.695 ms. Razonamiento requerido: sí.

## PC14 · ¿Cuál es el precio promedio, mínimo y máximo por concierto?

Conceptos: Concierto, Boleto. Propiedades: precio, tieneBoleto.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT ?concierto ?nombre (AVG(?precio) AS ?promedio) (MIN(?precio) AS ?minimo) (MAX(?precio) AS ?maximo) WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre; s:tieneBoleto/s:precio ?precio.
} GROUP BY ?concierto ?nombre ORDER BY ?nombre
```

Resultado real: **13 filas** con razonamiento; **13** sin razonamiento. Tiempo: 32.011 ms. Razonamiento requerido: no.

## PC15 · ¿Qué conciertos no tienen compras registradas?

Conceptos: Concierto, Compra. Propiedades: correspondeAConcierto.

Esperado: Hechos registrados, con filtros y agregaciones indicados en SPARQL.

```sparql
PREFIX s: <http://sonora.local/conciertos#>
SELECT DISTINCT ?concierto ?nombre WHERE {
 ?concierto a s:Concierto; s:nombre ?nombre.
 FILTER NOT EXISTS { ?compra a s:Compra; s:correspondeAConcierto ?concierto }
} ORDER BY ?nombre
```

Resultado real: **2 filas** con razonamiento; **2** sin razonamiento. Tiempo: 23.765 ms. Razonamiento requerido: no.

PC10 utiliza IRIs académicas efímeras, seleccionables desde los resultados; nunca las IRIs privadas de usuarios. PC13 consulta directamente `a s:Evento`, sin rutas que sustituyan al razonador.

PC15 expresa ausencia en el grafo consultado. Bajo mundo abierto no implica que el concierto carezca lógicamente de compras en todas las fuentes posibles.
