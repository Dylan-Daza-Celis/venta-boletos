# Diseño ontológico de Sonora

## Especificación y escenario motivador

El dominio es la venta y administración local de categorías de boletos para conciertos. La ontología representa eventos musicales, artistas, recintos, cuentas, roles y compras. No intenta modelar entradas físicas numeradas, pagos bancarios, contratos artísticos ni recomendaciones externas.

Una persona desea encontrar conciertos de un artista en un recinto, dentro de fechas y presupuesto, y comprar una cantidad de una zona disponible. El administrador modifica el programa y consulta ventas e ingresos. El estudiante necesita demostrar que un concierto es un Evento y un cliente es una Persona, aunque esos tipos no se hayan escrito explícitamente, y comprobar relaciones inversas y anuncios definidos con OWL.

## Metodología

Se aplican elementos de **METHONTOLOGY**: especificación de propósito y usuarios, conceptualización con glosario y taxonomía, formalización de relaciones y axiomas, implementación RDF/OWL, evaluación con pruebas y documentación para mantenimiento. Se complementa con **Grüninger y Fox**: escenario motivador, preguntas de competencia en lenguaje natural, formalización en SPARQL y evaluación de respuestas y dependencias de inferencia.

El mantenimiento parte del modelo canónico y de las preguntas: cambiar una propiedad exige actualizar el constructor de la TBox, las consultas y sus pruebas, regenerar ambas serializaciones y evaluar las respuestas. No existen dos esquemas mantenidos manualmente en paralelo. Los PDF académicos mencionados en la solicitud no estaban disponibles en el repositorio; no se atribuyen citas ni se afirma haberlos consultado.

## Glosario y diccionario de conceptos

| Concepto | Significado | Superclase |
| --- | --- | --- |
| Evento | Actividad programada con participantes | owl:Thing |
| Concierto | Evento musical con intérprete, recinto e inventario | Evento |
| ConciertoAnunciado | Concierto cuyo `proximamente` es verdadero | Concierto |
| Persona | Persona representada por una cuenta | owl:Thing |
| Usuario | Cuenta privada con rol explícito | Persona |
| Cliente | Cuenta con rol operativo `usuario` | Usuario |
| Administrador | Cuenta con rol operativo `admin` | Usuario |
| Boleto | Categoría o zona de inventario de un concierto | owl:Thing |
| Compra | Adquisición de una cantidad de una categoría | owl:Thing |
| Artista | Intérprete solista o agrupación | owl:Thing |
| Recinto | Lugar de celebración | owl:Thing |

Inventario disponible significa existencias restantes. Vendidos es la suma de cantidades registradas. Capacidad es la suma de vendidos y disponibles. Un artista puede ser una agrupación, por lo que no se lo clasifica automáticamente como Persona. No se crean clases para los contenedores XML `Conciertos`, `Compras` o `Usuarios`.

```mermaid
classDiagram
  Evento <|-- Concierto
  Concierto <|-- ConciertoAnunciado
  Persona <|-- Usuario
  Usuario <|-- Cliente
  Usuario <|-- Administrador
  Concierto --> Artista : esInterpretadoPor
  Concierto --> Recinto : seRealizaEn
  Concierto --> Boleto : tieneBoleto
  Compra --> Usuario : realizadaPor
  Compra --> Concierto : correspondeAConcierto
  Compra --> Boleto : adquiereBoleto
```

## Propiedades de objeto

Todas se declaran como `rdf:Property` y `owl:ObjectProperty`, con dominio, rango, etiqueta y comentario.

| Propiedad | Dominio | Rango | Axioma adicional |
| --- | --- | --- | --- |
| tieneParticipante | Evento | Artista | Superpropiedad de esInterpretadoPor |
| esInterpretadoPor | Concierto | Artista | Subpropiedad de tieneParticipante; inversa participaEn; funcional |
| participaEn | Artista | Concierto | Inversa de esInterpretadoPor |
| tieneBoleto | Concierto | Boleto | Inversa perteneceAConcierto |
| perteneceAConcierto | Boleto | Concierto | Funcional |
| seRealizaEn | Concierto | Recinto | Funcional |
| realizaCompra | Usuario | Compra | Inversa realizadaPor |
| realizadaPor | Compra | Usuario | Funcional |
| correspondeAConcierto | Compra | Concierto | Funcional |
| adquiereBoleto | Compra | Boleto | Funcional |

El modelo actual permite un intérprete principal y un recinto por concierto; si se amplía a festivales con varios intérpretes, deberá retirarse la funcionalidad de `esInterpretadoPor`. Las demás funcionalidades expresan la unicidad de concierto, comprador y categoría por registro operativo, sin imponer unicidad global de nombres.

## Propiedades de datos

Todas se declaran como `rdf:Property`, `owl:DatatypeProperty` y `owl:FunctionalProperty`. Cada recurso tiene como máximo un valor operativo de cada atributo. Esto no equivale a una comprobación cerrada de formularios; esa comprobación pertenece a la aplicación.

| Propiedades | Dominio | Rango | Uso |
| --- | --- | --- | --- |
| id, nombre | owl:Thing | xsd:string | Atributos compartidos; no acumulan dominios incompatibles |
| fecha | Concierto | xsd:date | Fecha local de celebración |
| hora | Concierto | xsd:time | Horario confirmado |
| inicio | Concierto | xsd:dateTime | Fecha y hora con desplazamiento local |
| descripcion, imagen | Concierto | xsd:string | Descripción y ruta de imagen |
| proximamente | Concierto | xsd:boolean | Marca que define ConciertoAnunciado |
| tipo | Boleto | xsd:string | Nombre de la categoría |
| precio | Boleto | xsd:decimal | Precio actual |
| disponibles | Boleto | xsd:integer | Existencias restantes |
| cantidad | Compra | xsd:integer | Cantidad adquirida |
| fechaCompra | Compra | xsd:dateTime | Instante de compra privado |
| ticketTipo | Concierto | xsd:string | Evidencia XML heredada |
| ticketPrecio | Concierto | xsd:decimal | Evidencia XML heredada |
| ticketDisponibles | Concierto | xsd:integer | Evidencia XML heredada, sin sumar inventario |
| username, password, apellidoPaterno, apellidoMaterno | Usuario | xsd:string | Datos privados; password contiene exclusivamente el hash scrypt |
| diaNacimiento, mesNacimiento, anioNacimiento | Usuario | xsd:integer | Datos privados de nacimiento |
| genero, correo, telefono, rol | Usuario | xsd:string | Perfil y rol explícito privados |
| usuario, nombreComprador, correoCompra, telefonoCompra | Compra | xsd:string | Campos heredados privados, si existían |

`nombre` se comparte entre recursos. La proyección académica solo copia nombres autorizados de conciertos, artistas y recintos; para cuentas genera una etiqueta genérica. Declarar un dominio de `Usuario` para `nombre` clasificaría incorrectamente conciertos como personas; por ello su dominio único es `owl:Thing`.

## Axiomas, restricciones y justificación

Las subclases permiten deducir `Concierto → Evento` y `Cliente/Administrador → Usuario → Persona`. La subpropiedad convierte un intérprete de concierto en participante de evento. Las inversas permiten recorrer la misma relación desde boletos, artistas o usuarios sin almacenar dos direcciones redundantes.

`Cliente owl:disjointWith Administrador` corresponde a los roles operativos excluyentes: un administrador no compra. La promoción retira el tipo anterior y sus compras en una transacción. Los roles desconocidos heredados conservan `Usuario` y su valor original sin clasificarse como administradores.

La clase anunciada se define mediante equivalencia e intersección:

```turtle
s:ConciertoAnunciado owl:equivalentClass [
  a owl:Class;
  owl:intersectionOf (s:Concierto [a owl:Restriction;
    owl:onProperty s:proximamente; owl:hasValue true])
] .
```

La pertenencia a esa clase se deriva por el razonador, y las búsquedas de anuncios la consultan directamente. La restricción `hasValue` y la intersección se mantienen dentro del perfil OWL 2 RL. No se añadieron propiedades transitivas, simétricas ni equivalencias artificiales.

## Individuos y ejemplos de tripletas

```turtle
@prefix s: <http://sonora.local/conciertos#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
s:concierto_demo a s:Concierto;
  s:nombre "Noches de Aurora";
  s:esInterpretadoPor s:artista_demo;
  s:tieneBoleto s:boleto_demo;
  s:proximamente false .
s:boleto_demo a s:Boleto;
  s:tipo "General"; s:precio "500.00"^^xsd:decimal; s:disponibles 50 .
```

Estos individuos pertenecen al seed sintético; no se insertan en la base real al arrancar ni al demostrar inferencias. Los tests utilizan individuos aislados en grafos temporales. Los identificadores históricos reales se preservan en la base privada y no se reproducen en esta documentación.

## Evaluación

Las 15 preguntas y sus consultas, conceptos, propiedades, resultados esperados y resultados reales se documentan en [preguntas de competencia](preguntas-competencia.md). Las pruebas y herramientas CLI comparan la misma consulta en ambos grafos: se comprueban la ausencia inicial de los tipos y relaciones esperados, su aparición en el cierre real y la retirada de conclusiones al eliminar premisas. Los datos privados se verifican durante la migración y el recurso RDF autorizado se vuelve a parsear en las pruebas. Ninguna herramienta académica forma parte de la interfaz operativa.
