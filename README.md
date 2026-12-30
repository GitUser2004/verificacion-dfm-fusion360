# Exploración de la API de Fusion 360

> La primera versión del verificador (add-in, motor y asesor) está en [prototipo/](prototipo/README.md).
> Este archivo documenta la exploración que la sustenta.

Demos para responder, con código que corre dentro de Fusion, qué puede detectar
la API durante el modelado paramétrico y qué no. Resultados medidos el
16-nov-2026 con Fusion 2706.1.17 sobre las dos piezas semilla de este proyecto;
las demos 01 a 12 se repitieron el 3-dic-2026 con Fusion 2707.1.23. De la 01 a la 06 y en la 11
dieron los mismos resultados.

## Cómo correrlas

1. Abre Fusion y arranca el add-in **ClaudeBridge** (Shift+S > Add-Ins > Run).
2. Desde esta carpeta:

```bash
python demos/puente.py 01_semilla_manufactura.py
```

El resumen sale en la terminal y el resultado completo queda en `salidas/<demo>.json`.
Los umbrales se pasan como `clave=valor`, por ejemplo `radio_herr_mm=2 "eje=[0,0,1]"`.

| Demo | Qué hace | ¿Escribe? |
|---|---|---|
| `01_semilla_manufactura` | Bloque con un defecto de fresado conocido por operación | Documento nuevo |
| `02_semilla_errores` | Pieza sana que se rompe cambiando parámetros; foto de la salud tras cada cambio | Documento nuevo |
| `03_historial_salud` | Salud y mensaje de cada operación, bocetos sin restringir, validez del cuerpo | No |
| `04_trazabilidad` | Cara → operación → parámetros; estabilidad de referencias | Restaura lo que toca |
| `05_mediciones_fresado` | Mide cada regla con cada técnica, cronometra y traza las violaciones | Crea y borra un análisis |
| `06_reproduccion_progresiva` | Reproduce el historial y revisa tras cada operación | Mueve el marcador y lo devuelve |
| `07_defectos_silenciosos` | Lleva un parámetro a un valor degenerado en 10 casos y compara lo que dice Fusion con lo que mide la geometría | Documentos nuevos que cierra sin guardar |
| `08_procesos` | Eje torneado, soporte fresado y soporte impreso: inyecta errores por parámetro, los rastrea por dos métodos, sugiere y verifica la corrección, y prueba valores degenerados | Documentos nuevos que cierra sin guardar |
| `09_revertir_no_restaura` | Caso mínimo: un parámetro vuelve a su valor y la pieza no | Documentos nuevos que cierra sin guardar |
| `10_piezas_nist` | Importa las once piezas de prueba de NIST y corre las reglas que no dependen del historial | Documentos nuevos que cierra sin guardar |
| `11_capturas_silenciosos` | Genera los 14 errores silenciosos, los resalta y guarda una imagen de cada uno | Documentos nuevos que cierra sin guardar; PNG en `capturas/silenciosos/crudas` |
| `13_silenciosos_en_piezas` | Repite los errores silenciosos sobre el eje torneado, el soporte fresado y el soporte impreso | Documentos nuevos que cierra sin guardar; PNG y JSON en `capturas/por_error/<error>/crudas` |
| `14_guardar_en_fusion` | Guarda en la nube de Fusion cada pieza con su error (40 archivos) | Archivos nuevos en `fusion360 / Taller / Errores silenciosos`; no repite los que ya existen |
| `12_perfil_maquina` | Compara las reglas con y sin perfil de máquina y herramientas | Documentos nuevos que cierra sin guardar |
| `17_extractor` | Extractor y motor del prototipo: piezas de prueba, diseño abierto o tiempos en NIST | Documentos nuevos que cierra sin guardar |
| `18_verificador` | Ciclo completo del prototipo (revisar, aconsejar, aplicar, revertir) y manejo del add-in | Documentos nuevos que cierra sin guardar |
| `19_deshacer` | Probar valores sin dejar pasos en Ctrl+Z: cambiar y devolver contra un comando que se cancela | Documentos nuevos que cierra sin guardar |
| `20_misma_receta` | Si los mismos parámetros dan siempre la misma pieza: caminos, orden de las aristas y recálculo completo | Documentos nuevos que cierra sin guardar |
| `21_avisos_pasajeros` | Arma piezas sanas en distinto orden, las revisa tras cada operación con el verificador del prototipo y cuenta los avisos que se van solos y los pendientes; con `actual=true`, lo mismo sobre el diseño abierto | Documentos nuevos que cierra sin guardar; con `actual=true` mueve el marcador y lo devuelve |
| `22_pendiente_o_error` | Arma casos que se ven igual, unos sin terminar y otros mal hechos, y comprueba que el verificador los distinga | Documentos nuevos que cierra sin guardar |
| `23_limites_fresado` | Arma piezas de medidas conocidas y comprueba paredes, roscas, agujeros y tamaño contra las reglas nuevas del prototipo; con `corregir=true`, también el consejo; con `nist=4`, los tiempos | Documentos nuevos que cierra sin guardar |
| `SondaEventos/` (add-in) | Registra los eventos de comando mientras modelas a mano | `salidas/eventos.jsonl` |

`comun.py` tiene las comprobaciones y utilidades compartidas, `procesos.py` las reglas por
proceso con sus fuentes y el rastreo, `piezas.py` las piezas paramétricas (las tres por proceso y
las pequeñas de los defectos silenciosos) y `puente.py` es el cliente. `capturas/anotar.py` se
ejecuta fuera de Fusion y rotula las capturas de la demo 11.

### Qué dato es de Fusion y cuál es cálculo propio

En `comun.py`, `procesos.py` y las demos 03, 04 y 05, los comentarios marcan el origen de cada
dato (la leyenda completa está al principio de `comun.py`):

| Marca | Significa | Ejemplos |
|---|---|---|
| `[FUSION]` | Sale tal cual de una propiedad o método de la API | `healthState`, `errorOrWarningMessage`, `ModelParameter.createdBy`, `Cylinder.radius`, `concaveEdges`, `findThicknessAtFace` |
| `[CALCULO]` | Lo calculamos combinando datos de Fusion | Mapa cara → operación, pared mínima del cuerpo, ángulo de filo, accesibilidad por rayos, huella |
| `[REGLA]` | Compara una medición con un umbral | Toda violación o alerta |

Convertir de cm a mm o traducir un enum a texto no cambia la marca. Cuando una llamada de la API
se usa como instrumento (por ejemplo `measureMinimumDistance` entre dos caras que elegimos), la
llamada lleva `[FUSION]` y la lógica que decide qué medir lleva `[CALCULO]`. Para listar todo lo
que viene directo de Fusion:

```bash
grep -n "\[FUSION\]" demos/*.py
```

## Asesor de diseño: detectar, localizar, aconsejar

| Pregunta | Respuesta | Evidencia |
|---|---|---|
| ¿La API avisa cuando una operación falla? | Sí. Cada elemento del historial tiene `healthState` y `errorOrWarningMessage`. Cambiar el parámetro no lanza excepción: hay que leer la salud después. | Demo 02 |
| ¿Se ve la propagación? | Sí. Con `ranura_x = 100 mm`: Ranura queda en *Warning* ("No target body!") y RedondeoRanura en *Error* ("The edge reference is lost..."). | Demos 02 y 03 |
| ¿Dice cuál fue la causa? | No. Solo los síntomas. El primer elemento no sano y el último parámetro cambiado hay que deducirlos con un registro propio de cambios. | Demo 03 |
| ¿Hay un grafo de dependencias entre operaciones? | No. Solo piezas sueltas: `profile` → boceto, `dependentParameters` entre parámetros. Las aristas de un redondeo solo se leen retrocediendo el historial (13 ms). | Demo 04 |
| ¿Bocetos sin restringir? | Sí, por boceto y por curva (`isFullyConstrained`). Fusion no los marca como error. | Demo 03 |
| ¿Hay defectos que Fusion no marca? | Sí. Un redondeo exterior de 21 a 30 mm en una pieza de 40 mm queda *Healthy* y cambia la topología en silencio; recién falla a 45 mm. | Prueba puntual |
| ¿Los mensajes sirven tal cual? | No. Llegan concatenados sin separador y con HTML; hay que limpiarlos. | Demo 02 |

## Asistente de manufactura: qué se puede medir

Pieza semilla de 37 caras, herramienta por +Z, fresa de 6 mm.

| Regla | Técnica | Resultado | Tiempo |
|---|---|---|---|
| Esquina interna viva | `BRepBody.concaveEdges` + dirección de la arista | 14 detectadas: las 12 sembradas y 2 dentro del socavado lateral | 20 ms |
| Radio interno mínimo | Caras cilíndricas cóncavas paralelas a la herramienta | 4 de 4 (1 mm contra 3 mm) | 8 ms |
| Agujero profundo | Cilindro cóncavo de vuelta completa | D3 x 28 mm, relación 9.33 | incluido arriba |
| Relación de aspecto de cavidad | Extrusiones de corte del historial | Ranura 26 x 4 mm, relación 6.5 | 9 ms |
| Relación de aspecto de cavidad | `adsk.cam.RecognizedPocket.recognizePockets` | Mismos números; funciona desde Design | 45 ms |
| Agujeros con la API de Manufacture | `RecognizedHole.recognizeHolesWithInput` | No disponible: pide la Manufacturing Extension | - |
| Espesor de pared | `BRepBody.findThicknessAtFace` (preliminar) | 0.5 mm, correcto; no dice la cara opuesta | 5 ms |
| Espesor de pared | Rayo hacia dentro del sólido | 0.5 mm, y da la cara opuesta | 4 ms |
| Accesibilidad | Rayo hacia la herramienta desde cada cara | 4 caras del socavado tapadas | 5 ms |
| Análisis nativo *Minimum Radius* | Creado desde la API | Un solo número global (0.0001 mm), sin caras: no sirve como medición | 10 ms |
| Validez topológica | No hay verificador en la API | Solo indicadores: sólido, cáscaras cerradas, aristas degeneradas, caras diminutas | 2 ms |

## Trazabilidad

- **Cara → operación** no existe en la API. Invertiendo `Feature.faces` quedaron 37 de 37 caras con una sola operación de origen.
- **Operación → parámetro**: `ModelParameter.createdBy` y `role` ("Radius", "AlongDistance"...). Hasta el parámetro de usuario con `dependentParameters`.
- **Momento de aparición**: reproduciendo el historial, las 24 violaciones aparecen en el paso de la operación que las origina, y coincide con el origen por caras en 24 de 24. Son 20 lugares: las cuatro esquinas de CajaB cuentan dos veces, vivas y después con R1.
- **Dos padres**: la pared delgada se traza a CajaA y CajaD; entre los candidatos aparece `33 mm + pared_AD`, pero también otros 11 parámetros.
- **Sin parámetro**: una esquina viva no tiene parámetro de radio; la corrección es añadir una operación.
- **Identidad tras recalcular**: `tempId` cambia (solo 6 de 37 lo conservan); `entityToken` sobrevive en 37 de 37.

## Tiempo real

- **Disparador**: no hay evento de operación. `commandTerminated` sí avisa: crear un redondeo a mano dispara `FusionFilletEdgesCommand`, editarlo `FusionDcFilletEditCommand`. En deshacer y rehacer el cambio aparece en `ActivateEnvironmentCommand`.
- **Ruido**: `SelectCommand` y `CommitCommand` se disparan todo el tiempo. Comparar `revisionId` de cuerpos y bocetos cuesta 0.5 ms y dice si algo cambió.
- **Punto ciego**: los cambios hechos por la API u otro add-in no disparan ningún evento.
- **Costo**: revisión rápida tras cada operación, 39 ms como máximo; todas las técnicas juntas, 142 ms.

## Avisos pasajeros

Revisar tras cada operación también marca lo que el diseñador todavía no terminó. La demo 21 arma tres piezas que
**terminan sanas** (el soporte, una tapa y una brida, de 3 a 9 operaciones) en distinto orden, y en cada paso las revisa
con el verificador del prototipo. Como terminan sanas, todo lo que avisa en el camino se va solo. «Aviso» es aquí
una violación o una recomendación. Medido el 25-dic-2026 con Fusion 2707.1.38, antes y después de separar lo pendiente:

| Cuándo se redondean las cajas | Operaciones que duran | Antes: avisos pasajeros | Pasos con alguno a la vista | Ahora: avisos pasajeros | Pasos con alguno a la vista |
|---|---|---|---|---|---|
| Ya dibujadas redondas en el boceto | - | 0 | 0 de 25 | 0 | 0 de 25 |
| Enseguida | 1 | 5 | 5 de 30 (17 %) | 0 | 0 de 30 |
| Al final del historial | 2 a 4 | 5 | 17 de 30 (57 %) | 0 | 0 de 30 |
| 25 órdenes al azar | 1 a 6, mediana 2 | 55 | 157 de 294 (53 %) | 1 | 2 de 294 (1 %) |

**Lo que se vio antes** (datos en el commit `e7945f2`):

- **Cada caja que no nace redondeada daba un aviso: la esquina viva.** En ese momento no hay cómo saber si el redondeo
  falta o si todavía no le tocó.
- **Esperar no lo arregla.** Con una operación de espera quedarían los 5 avisos de quien redondea al final y 34 de los 55
  al azar. Y redondear al final es lo recomendado:
  [Autodesk](https://www.autodesk.com/products/fusion-360/blog/get-smart-with-fusion-360-fillet-best-practices/)
  aconseja hacerlo más adelante en el historial, y la estrategia RMS lo pone siempre al final
  ([Camba, Contero y Company, 2016](https://riunet.upv.es/bitstream/10251/82267/3/CAD%202016%20preprint%20M%20Contero.pdf),
  p. 7 del PDF). Con más operaciones durarían más.
- **Con la topología pasaba lo mismo.** Un documento vacío ya salía como «1 violación». Con la torre de la brida como
  cuerpo aparte, «más de un cuerpo» duraba 7 operaciones, y mientras tanto no se revisaba nada más.

**Lo que cambió.** Lo que quizá solo falta terminar (una esquina sin redondear, cuerpos sin unir, el documento vacío) sale
como **pendiente**, en gris, y no frena el resto de la revisión. Solo la revisión final, que pide el diseñador, lo cuenta
como violación.

- **Pendiente no es mal hecho.** Un redondeo que no cupo y un corte que partió la pieza (errores 15 y 9 de la lista de
  abajo) se ven igual, y siguen siendo violación. Se distinguen por la operación que hizo las caras o creó el cuerpo. La
  demo 22 arma 18 casos de los dos tipos y acierta en los 18. Uno más no: un saliente reflejado que cae fuera de la
  pieza sale como pendiente hasta la revisión final.
- **No se pierde nada.** En la semilla, que tiene defectos de verdad, la revisión final encuentra los mismos 21 lugares.
  Los 35 armados sanos la pasan limpios.
- **El precio:** 14 de esos 21 lugares son esquinas vivas. Están a la vista como pendientes desde que aparecen, pero
  recién la revisión final las llama error. Los otros 7 se avisan en el momento, como antes.
- **El único aviso pasajero que queda** es un R4, chico para una caja de 16 mm hasta que otra caja la dejó en 6. Pero estas
  piezas casi no ponen a prueba las demás reglas: un agujero hecho antes de rebajar su zona también podría darlo.

Reproducir el historial da lo mismo que revisar en vivo (245 de 245 momentos). Por eso la demo sirve con piezas ajenas,
de las que solo se tiene el archivo: se abre la pieza y se corre
`python demos/puente.py 21_avisos_pasajeros.py actual=true salida=<nombre>`.

Límites: las piezas son propias y cortas, se cuentan operaciones y no minutos, y nada de esto dice cuánto le molesta un
aviso a una persona.

**Un error que apareció al prepararla para piezas ajenas.** Fusion entrega un grupo cerrado del historial como un solo
elemento, y el verificador dejaba de revisar las cavidades que tenía dentro, sin decirlo: con la semilla agrupada perdía
`ancho_ranura` y `relacion_cavidad`, y solo reconocía el origen de 13 de las 37 caras. Corregido en `comun.py` y
`procesos.py`: ahora da lo mismo con el grupo abierto o cerrado.

## Defectos que Fusion acepta como sanos

Demo 07: 10 casos, 52 pasos. En cada paso se cambia un parámetro y se compara el
estado de salud de Fusion con indicadores propios (`indicadores_geometricos` en `comun.py`).

| Resultado | Pasos |
|---|---|
| Fusion avisó (advertencia o error) | 3 |
| Fusion dijo "sano" y un indicador geométrico saltó | 28 |
| Fusion dijo "sano", ningún indicador saltó, pero la topología o el sentido cambió | 11 |
| Paso normal | 10 |

| Qué se hizo | Qué quedó | Fusion | Qué lo detecta |
|---|---|---|---|
| Pared entre cajas, pared exterior, suelo o alma de 0.001 a 0.5 mm | Pieza válida con una pared de una micra | Sano | Distancia mínima exacta entre caras no adyacentes, con material entre ellas |
| Caja de 0.001 mm de ancho | Rendija de una micra | Sano | La misma distancia, con aire entre las caras |
| Agujero tangente a una cara, dos agujeros tangentes, tapa apoyada solo en el borde de una caja | Arista compartida por cuatro caras (no variedad) | Sano | Aristas con un número de co-aristas distinto de 2 |
| Agujero que rompe la cara exterior | Filo de 29° | Sano | Ángulo entre las dos caras de cada arista convexa |
| Tapa que cubre una caja | Vacío interno cerrado, imposible de mecanizar | Sano | Cáscara marcada como vacío |
| Ranura que llega al fondo; tapa más chica que la caja | La pieza queda en dos cuerpos | Sano | Conteo de cuerpos sólidos |
| Unión extruida hacia dentro del cuerpo | Operación que no cambia nada | Sano | Huella (cuerpos, caras, volumen, área) antes y después |
| Pared 0, suelo 0, agujeros solapados, redondeo de media pieza o más | Las cajas se funden, la caja ciega pasa a pasante, desaparecen caras | Sano | Nada geométrico: solo comparar el número de caras con el estado anterior |
| Cota de boceto negativa (-1 mm, -2 mm) | El parámetro muestra el valor negativo; la caja quedó como con el valor positivo | Sano | Nada geométrico: revisar el signo del parámetro |
| Altura 0, ancho 0, redondeo de 45 mm | Fusion avisa, pero deja en pantalla la geometría del paso anterior | Aviso | - |

Costo de todos los indicadores por paso: 42 ms de media y 82 a 103 ms como máximo el 16-nov;
60 a 70 ms de media y 191 ms como máximo el 3-dic. En piezas de 6 a 17 caras.

Lo que enseñó sobre la API:

- `measureMinimumDistance` no garantiza qué punto corresponde a qué cara; hay que comprobarlo con `isPointOnFace`.
- **Entre dos caras planas paralelas puede devolver la distancia entre los planos infinitos**, con puntos que no caen sobre las caras. Dos paredes desfasadas 0.4 mm que no se solapan de frente dieron 0.4 mm en vez de 0.5657; con 3 mm de desfase lateral, 0.4 en vez de 3.03. Arista contra arista sí mide bien, y entre cilindro y cilindro o plano y cilindro la medida fue correcta. `distancia_entre_caras` (en `comun.py`) lo detecta con `isPointOnFace` y, si las caras no se solapan, mide entre sus aristas. Se vio en Fusion 2707.1.23.
- **La menor distancia entre dos caras no vecinas no siempre es una pared o una rendija.** Las dos caras a los lados de un redondeo de radio r quedan a r·√2: un bloque macizo con esquinas de 0.5 mm daba una "pared" de 0.707 mm. Ahora solo cuentan los pares con normales enfrentadas (120° o más entre sí), más los escalones menores que 0.01 mm.
- `revisionId` cambia aunque la geometría no cambie, así que no sirve para saber si una operación tuvo efecto.
- Una unión sin efecto se queda con una cara de otra operación en `Feature.faces`: el origen por caras se desplaza.
- `r` no es un nombre de parámetro válido.

### Lista con capturas

Demo 11 y `capturas/anotar.py`. Las láminas, con el antes y el después de cada caso, están en
[capturas/silenciosos](capturas/silenciosos/README.md); `todas.png` las reúne en una sola hoja.
Se generaron con Fusion 2707.1.23 y en los 14 casos el historial quedó completamente sano.

| # | Error | Qué se cambió | Qué lo detecta |
|---|---|---|---|
| 1 | Pared de 0.001 mm entre dos cajas | `pared` = 0.001 mm | Distancia mínima entre caras no vecinas |
| 2 | Suelo de 0.001 mm en una caja ciega | `prof` = 19.999 mm | La misma distancia |
| 3 | Rendija de 0.001 mm | `ancho` = 0.001 mm | La misma distancia, con aire en medio |
| 4 | Agujero tangente a la cara exterior | `dist` = 4 mm | Arista compartida por cuatro caras |
| 5 | Dos agujeros tangentes | `paso` = 8 mm | Arista compartida por cuatro caras |
| 6 | Tapa apoyada solo en el borde | `lado` = 20 mm | Cuatro aristas compartidas por cuatro caras |
| 7 | Vacío interno cerrado | `lado` = 24 mm | Cáscara marcada como vacío |
| 8 | Filo de 29° | `dist` = 3.5 mm | Ángulo entre las caras de cada arista |
| 9 | Pieza partida en dos | `prof_corte` = 20 mm | Conteo de cuerpos |
| 10 | Operación que no hace nada | `alto` = -5 mm | Comparar el cuerpo antes y después de la operación |
| 11 | Pared 0: las dos cajas se funden | `pared` = 0 mm | Nada geométrico; solo comparar con el estado anterior |
| 12 | Cota negativa aceptada | `ancho` = -2 mm | Nada geométrico; revisar el signo del parámetro |
| 13 | Redondeo de 30 mm en una pieza de 40 mm | `radio_ext` = 30 mm | Nada geométrico; solo comparar |
| 14 | El parámetro vuelve a su valor y la pieza no | `ranura_prof` 1.5 → 15 → 1.5 mm | Huella distinta y vacío interno |

Los casos 1 a 9 son geometría degenerada, mala para cualquier proceso. Los casos 10 a 13 son
geometría válida que ya no corresponde a lo que dicen los parámetros: pueden ser intencionales y
conviene preguntarlos, no bloquearlos. El 14 rompe la reversibilidad del modelo paramétrico.

Cómo se capturan: `Viewport.saveAsImageFileWithOptions` vuelve a dibujar la vista en memoria,
sin mirar la pantalla. Las caras del defecto se pintan con una apariencia roja; las líneas de
espesor cero se marcan con un tubo rojo de 0.7 mm dibujado como gráfico auxiliar, que no forma
parte del modelo; el caso 14 usa un análisis de corte por el eje.

### Los mismos errores en las piezas de ejemplo

Demo 13 y `python capturas/anotar.py por_error`. En [capturas/por_error](capturas/por_error/README.md) hay una carpeta por error con el mismo nombre que su lámina (`01_pared_micra` ... `14_boceto_espejo`). Cada una tiene la lámina del bloque de prueba y la de cada pieza de ejemplo donde el error se puede producir cambiando solo sus parámetros; su README dice por qué no aplica en las demás.

De 42 combinaciones error-pieza, 26 se reprodujeron y 16 no aplican. De las 26, 23 son silenciosas. En tres Fusion sí avisa: el chavetero y la caja que no cortan nada ("No target body"), y el salto del boceto en el soporte fresado, donde solo avisa de dos aristas perdidas en el redondeo y no de que la caja quedó medio fuera de la placa. Dos casos no salieron como en el bloque: con ancho negativo la ranura del eje se mete en el hombro y la ventana del impreso se corre 4 mm, en vez de quedar igual que con el valor positivo.

Las 40 piezas con su error (14 del bloque y 26 de las piezas de ejemplo) están guardadas en Fusion, en el proyecto **Taller** del hub `fusion360`, carpeta `Errores silenciosos/<NN_error>`, con nombres como `01_pared_micra - eje torneado` (demo 14). Conservan el historial, así que al abrirlas se puede cambiar el parámetro y ver aparecer o desaparecer el error; las caras del defecto quedan en rojo. Reabrí tres (incluido el eje del caso 14) y la geometría coincide con la de las capturas.

### Dos errores más, que el historial no muestra

Demo 20 (24-dic-2026, Fusion 2707.1.38), resultados en `salidas/20_misma_receta.json`. Aparecieron al investigar por
qué una misma prueba daba a veces 2 esquinas vivas y a veces 4.

**15. El orden en que se eligieron las aristas de un redondeo decide si después falla.** Una caja de 30 mm con cuatro
esquinas de 4 mm se angosta a 5 mm, donde dos radios de 4 ya no caben. Se construyó con los 24 órdenes posibles de
elegir las cuatro aristas, dos veces:

| Las dos primeras aristas elegidas | Órdenes | Resultado al angostar |
|---|---|---|
| Las dos de un mismo extremo angosto | 8 | Fusion falla: "The fillet/chamfer could not be created" |
| Cualquier otro par | 16 | Fusion la da por sana, con esquinas vivas donde los radios se cruzan |

Los 48 resultados cumplen la regla. El historial se ve igual en los dos casos. Las reglas de fresado lo detectan siempre,
porque quedan esquinas vivas. El soporte de la demo 18, hecho 21 veces con el mismo código, falló en 4: lo más probable
es que la API no entregue siempre las aristas en el mismo orden, pero en esas corridas no se registró.

**16. Recalcular todo borra el aviso de un boceto que no se pudo resolver.** Si un parámetro pide algo imposible, Fusion
avisa y deja la geometría anterior. Al recalcular todo (*Compute All*) el aviso desaparece, y la pieza queda "sana" y
"totalmente restringida" con una cota que no se cumple:

| Pieza | Parámetro | La cota pide | El boceto mide | Fusion tras recalcular |
|---|---|---|---|---|
| Eje | `l2` = 0 mm | 0 mm | 40 mm | Sano |
| Eje | `d2` = 30 mm | 15 mm (radio) | 20 mm | Sano |
| Impreso | `nervio_esp` = 0 mm | 0 mm | 1.6 mm | Sano |

De 54 cambios probados en las tres piezas, Fusion avisó en 5, y en 3 de esos el aviso desaparece así. Se detecta
comparando cada cota lineal con la distancia real entre los puntos que acota (`cotas_que_no_cumplen`): encontró los tres
casos y ninguno en las piezas originales. Todavía no está en el verificador. No se probó si pasa lo mismo al guardar y
volver a abrir.

En los otros 51 cambios, recalcular todo 8 veces dio siempre la misma pieza (29 a 159 ms cada vez).

### Qué dicen Autodesk y los usuarios

- **Autodesk describe estos defectos, pero no los detecta en sólidos.** Su serie "The 7 Deadly Sins of Fusion 360 3D Modeling" lista casi-coincidencia, caras astilla, topología no variedad, casi-tangencia, alta curvatura, singularidades y tolerancias holgadas. Para las caras astilla dice que son muy difíciles de identificar y propone buscarlas a mano, seleccionando aristas y haciendo zoom.
- **El ejemplo de no variedad de Autodesk es el que se reprodujo aquí**: dos volúmenes que comparten una arista.
- **La única revisión de manufacturabilidad nativa es Design Advice**: se corre a pedido, pertenece a una extensión de pago y solo cubre inyección de plástico (espesor, contrasalidas, desmoldeo y filos). La ayuda no menciona el mecanizado.
- **Los usuarios piden un chequeo de espesor de pared desde hace años** en el foro de ideas de Autodesk (según el resumen de la búsqueda; no abrí esos hilos).
- **Un boceto totalmente restringido puede saltar a otra solución válida** tras un cambio aguas arriba, sin error. Un usuario lo reporta en el foro y otro confirma que lo reproduce. No se reprodujo aquí.
- **SolidWorks sí bloquea la geometría de espesor cero** con un mensaje de error y tiene un análisis de geometría para caras astilla, aristas cortas y filos (según el resumen de la búsqueda; sus páginas de ayuda no cargaron).

Fuentes:

- [The 7 Deadly Sins Pt. 1: High Curvature & Near Tangency](https://www.autodesk.com/products/fusion-360/blog/fusion-360-3d-modeling-high-curvature-near-tangancy/)
- [The 7 Deadly Sins Pt. 2: Near Coincidence & Sliver Faces](https://www.autodesk.com/products/fusion-360/blog/fusion-360-3d-modeling-near-coincidence-silver-faces/)
- [The 7 Deadly Sins Pt. 3: Singularities & Non-Manifold Topology](https://www.autodesk.com/products/fusion-360/blog/fusion-360-3d-modeling-singularities-non-manifold-topology/)
- [Design Advice (ayuda de Fusion)](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-DESIGN-ADVICE.htm)
- [Design Advice: Make Better Design Decisions in Fusion 360](https://www.autodesk.com/products/fusion-360/blog/design-advice-make-better-design-decisions-in-fusion-360/)
- [Misleading fully constrained sketches (foro de Autodesk)](https://forums.autodesk.com/t5/fusion-design-validate-document/misleading-fully-constrained-sketches/m-p/12881468)
- [Wall thickness check (foro de ideas de Autodesk)](https://forums.autodesk.com/t5/fusion-360-ideastation-archived/wall-thickness-check/m-p/5506033)
- [BRepBody.findThicknessAtFace (ayuda de la API)](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/BRepBody_findThicknessAtFace.htm)
- [Error Message - Zero Thickness Geometry (ayuda de SolidWorks)](https://nexthelp.solidworks.com/2024/english/SolidWorks/sldworks/HIDE_NON_MANIFOLD.htm)
- [Geometry Analysis (ayuda de SolidWorks)](https://help.solidworks.com/2018/English/SolidWorks/Sldworks/c_geometry_analysis_overview.htm)

## Tres procesos: torneado, fresado e impresión FDM

Demo 08. Las piezas son modelos paramétricos propios con dimensiones típicas de plano
(`piezas.py`): un eje escalonado de 120 mm con ranura de salida, redondeo de hombro, agujero
axial y chavetero; una placa fresada de 100 x 60 x 20 mm con caja redondeada y cuatro agujeros
en patrón; y un soporte para imprimir con pared, ventana, nervio, saliente inclinado y agujeros.
No se importó un plano concreto: un archivo importado no trae historial y sin historial no hay
parámetros que romper. Los casos de prueba públicos de NIST (planos y STEP de piezas mecanizadas)
quedan como referencia para validar con geometría ajena.

Las tres piezas sanas no violan ninguna regla de su proceso (cero falsos positivos). El
chavetero del eje sale como información: "requiere una operación secundaria de fresado".

### Errores inyectados cambiando un parámetro

Cifras del 24-dic-2026, ya con los límites validados. Son las mismas que con los anteriores: dos casos
tuvieron que cambiar de valor para seguir siendo violación (`d_agujero` de 4 a 1.5 mm y `l3` de 160 a 700 mm).

| | Resultado |
|---|---|
| Errores inyectados | 18 (6 de torneado, 5 de fresado, 7 de FDM) |
| Fusion avisó | 0 |
| La regla del proceso lo detectó | 18 |
| Rastreo por caras llega al parámetro cambiado | 16 de 18 |
| Rastreo por sensibilidad lo pone primero / entre los dos primeros | 15 / 17 de 18 |
| Parámetros candidatos que deja cada método | 3.2 por caras, 1.6 por sensibilidad |
| Costo de cada método | 16 a 20 ms por caras, 1.1 a 1.4 s por sensibilidad (16-nov, 3-dic y 24-dic) |
| Corrección sugerida que resuelve sin crear otra violación | 17 de 18 |

Los dos métodos de rastreo:

- **Por caras**: violación → caras → operación (`Feature.faces`) → parámetros de la operación y de su boceto → parámetros de usuario. Es inmediato, pero necesita código por tipo de operación: para un patrón hay que retroceder el historial y leer qué operación copia, y para un agujero hay que saber que su posición vive en un punto de boceto. No sirve para reglas globales (largo máximo, volumen de impresión), que no tienen caras propias.
- **Por sensibilidad**: se mueve cada parámetro de usuario un 1 %, se recalcula y se mira cuánto cambia la medida. No usa caras ni historial, funciona con reglas globales y da de paso la pendiente para corregir. Cuesta un recálculo por parámetro.

Lo que mostró:

- **Cuando la regla es un cociente o una diferencia, hay dos culpables igual de válidos.** La pared del agujero axial depende de `d3` y `d_agujero`; la relación del agujero, de `prof_agujero` y `d_agujero`. La sensibilidad los empata. Cuál tocar es una decisión de intención de diseño.
- **La corrección sale de la pendiente y se verifica**: se estima el valor que lleva la medida al umbral, se aplica, se vuelve a medir y se revierte. En 15 casos bastó un paso y en 3 hicieron falta dos.
- **La verificación atrapó una corrección dañina.** Con la ventana de 20 mm chocando contra el agujero horizontal, lo que limita el voladizo es el agujero; la corrección propuesta lo agranda hasta partir la pieza en dos, y la segunda medición lo detecta.
- **Un cambio produce defectos en otra parte.** Abrir el saliente a 60° deja además una rendija de 0.2 mm contra la pared. Antes se informaba también que agrandar el agujero horizontal dejaba 0.16 mm de material sobre el nervio: era falso, la medida salía de una esquina en la superficie de la pared.

### Valores degenerados en las tres piezas

29 pasos: Fusion avisó en 3 y en 19 dio la pieza por sana con una alerta geométrica o de regla.
Ejemplos: cuello del eje de 0.2 mm, eje partido en dos por la ranura, agujeros tangentes al borde
de la placa (4 aristas no variedad), esquina de la placa suelta como segundo cuerpo, nervio y
pared de una micra.

### Devolver un parámetro a su valor no siempre devuelve la pieza

Demo 09. La ranura de salida del eje es un rectángulo de boceto totalmente restringido, con su
posición radial acotada desde el eje como `d1/2 - ranura_prof`.

| Paso | `ranura_prof` | Rectángulo de la ranura (y, mm) | Pieza | Fusion |
|---|---|---|---|---|
| Original | 1.5 mm | 13.5 a 16.0 | 1 cuerpo, 17 caras, 83 744 mm³ | Sano |
| Ida | 15 mm | 0 a 16.0 | Partida en 2 cuerpos | Sano |
| Vuelta | 1.5 mm | -13.5 a -11.0 | 1 cuerpo, 19 caras, 83 570 mm³, vacío interno | Sano |

Al pasar la cota por cero, el boceto resuelve al otro lado del eje (una solución espejo, igual de
válida para sus restricciones). La ranura queda como un anillo hueco enterrado en el eje, el
boceto sigue "totalmente restringido" y ni recalcular todo ni mover el parámetro la devuelven.
Si el viaje llega solo a 14.999 mm, la pieza sí vuelve a ser la misma.

Lo detectan tres cosas: la huella (cuerpos, caras, volumen, área) distinta de la original, la
cáscara marcada como vacío, y la regla de rincón de hombro vivo, porque la ranura de salida ya
no está. Consecuencia para el complemento: revertir una corrección poniendo el valor anterior
no garantiza nada; hay que comparar la huella después de revertir.

Hay una forma mejor para *probar* valores (demo 19): hacerlo en la vista previa de un comando y cancelarlo.
Fusion descarta la transacción, la pieza vuelve idéntica también en este caso y no queda ningún paso en
Ctrl+Z. Detalle en [docs/pruebas_interfaz.md](docs/pruebas_interfaz.md).

### Umbrales usados y su fuente

Los de fresado y torneado siguen desde el 24-dic-2026 a [docs/validacion_reglas.md](docs/validacion_reglas.md),
donde están las fuentes de cada uno. Donde las fuentes difieren hay dos niveles: aviso (recomendado) y
violación (límite).

| Proceso | Regla | Aviso | Violación | Antes |
|---|---|---|---|---|
| Torneado | Largo / diámetro, con contrapunto | - | 8 | Igual |
| Torneado | Pared mínima | 0.8 mm | 0.5 mm | Solo 0.5 |
| Torneado | Ancho mínimo de ranura exterior (el del inserto) | - | 1.2 mm | Igual |
| Torneado | Diámetro mínimo (límite de un servicio) | - | 0.76 mm | Igual |
| Torneado | Diámetro y largo máximos (torno de referencia Haas TL-1) | - | 203 y 762 mm | 100.33 y 228.6, la oferta de Protolabs |
| Torneado | Radio de rincón de hombro (punta del inserto) | - | 0.4 mm | Igual |
| Fresado | Profundidad de cavidad / ancho | 4 | El alcance de la fresa, con perfil | 4 como violación |
| Fresado | Radio interno | 1/3 de la profundidad, y 4 mm con fresa de 6 | 1/6 de la profundidad, y 3 mm con fresa de 6 | 1/3 como violación |
| Fresado | Pared mínima en metal | - | 0.8 mm | Igual |
| Fresado | Profundidad de agujero / diámetro | 4 | 10 | 4 como violación |
| Torneado | Profundidad de agujero axial / diámetro | - | 4 | Igual |

| Proceso | Regla | Umbral | Fuente |
|---|---|---|---|
| FDM | Voladizo sin soporte | 45° | Makerverse |
| FDM | Luz sin apoyo | 5 mm | Makerverse |
| FDM | Agujero horizontal sin soporte | 8 mm | Makerverse |
| FDM | Pared mínima | 0.8 mm | Dos anchos de extrusión (resumen de búsqueda) |
| FDM | Agujero vertical mínimo | 2 mm | Guía universitaria (resumen de búsqueda) |
| FDM | Holgura mínima y volumen de impresión | 0.5 mm; 220 x 220 x 250 mm | Sin fuente |

Fuentes:

- [Design Guidelines: CNC Turning (Protolabs)](https://www.protolabs.com/services/cnc-machining/cnc-turning/design-guidelines/)
- [How to design parts for CNC machining (Hubs)](https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/)
- [The Fused Deposition Modeling (FDM) Design Guide (Makerverse)](https://www.makerverse.com/resources/the-fused-deposition-modeling-fdm-design-guide/)
- [Best Practices: Designing for CNC Turning (Makerverse)](https://www.makerverse.com/resources/best-practices-designing-for-cnc-turning/)
- [Design Guideline FDM (Universidad de Zúrich)](https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf)
- [MBE PMI Validation and Conformance Testing: planos y modelos de prueba (NIST)](https://www.nist.gov/el/systems-integration-division-73400/mbe-pmi-validation-and-conformance-testing/download-free-cad)

## Piezas ajenas: casos de prueba de NIST

Demo 10. Once piezas mecanizadas del proyecto *MBE PMI Validation and Conformance Testing* de
NIST (CTC-01 a 05 y FTC-06 a 11), descargadas de nist.gov a `demos/referencias/nist/` (14 MB; incluye
los planos en PDF). NIST permite usarlas sin restricciones y pide que se le reconozca. Nadie las
diseñó para estas reglas, así que lo que salta hay que revisarlo. Suman 2 342 caras; la mayor
tiene 493.

| Cómo se evalúa | Alertas |
|---|---|
| Eje de herramienta fijo en +Z, como en las demos 05 y 08 | 922 |
| Cada rasgo desde el montaje por el que se puede mecanizar | 222 |
| Además con dos niveles de umbral y un filtro de grabados | 151: 57 violaciones, 88 avisos, 6 informativas |
| Con los límites validados (24-dic-2026) | 201: 69 violaciones, 126 avisos, 6 informativas (953 con eje fijo) |

Las reglas corrieron en las once piezas sin excepciones. Lo que mostró la revisión:

- **El eje fijo no sirve en piezas reales.** 700 de las 922 alertas eran caras "tapadas" o esquinas mal clasificadas por mirar todo desde +Z. Evaluando seis montajes, una arista cóncava solo cuenta como esquina viva si la única forma de llegar es a lo largo de ella (pared contra pared); si la herramienta puede venir de frente a una de las dos caras es una unión suelo-pared normal.
- **Las 105 "esquinas vivas" eran el logotipo NIST grabado**, comprobado en pantalla en CTC-01 y por posición en las demás. Son ciertas técnicamente e irrelevantes en la práctica. Un filtro por profundidad relativa las reconoce en 6 piezas y falla en 2 (FTC-06 y FTC-08), donde el grabado es más hondo: 28 de las violaciones que quedan siguen siendo el logotipo.
- **Otras 29 violaciones dependen de la herramienta supuesta**: redondeos internos de 1.5 a 2.75 mm contra una fresa de 6 mm. Con una fresa de 3 mm pasarían.
- **El límite de 1/6 separa los casos difíciles.** Con los límites validados, 12 avisos pasan a violación: ocho redondeos de 3.05 mm a 42 mm de fondo (FTC-08) y cuatro de 25 mm a unos 266 y 306 mm (CTC-02). Antes se confundían con los demás avisos.
- **Recomendar una fresa más chica que el radio agrega ruido en piezas en pulgadas.** Los 50 avisos nuevos son radios de 3.18 a 3.52 mm contra los 4 mm recomendados con fresa de 6; 37 miden 3.175 mm (1/8 de pulgada).
- **Un umbral de guía no es un límite duro.** El radio de "un tercio de la profundidad" marcaba redondeos de 10 mm en una caja de 50 mm, perfectamente mecanizables; y los agujeros entre 4 y 10 diámetros son habituales. Por eso ahora hay dos niveles: recomendado (aviso) y límite (violación).
- **45 caras no las alcanza ningún montaje de 3 ejes.** En CTC-02 son las caras interiores de una carcasa que parece de fundición y el logotipo sobre una cara inclinada. La regla no se equivoca, pero la pieza no se hace entera por fresado: hace falta saber el proceso por cara. Las de las otras cuatro piezas no se revisaron una por una.
- **En una pieza nativa de Fusion el grabado no habría que adivinarlo**: saldría de un texto de boceto o de una operación Emboss. Es el argumento a favor de usar el historial en vez de la geometría sola.

No encontré ningún defecto de diseño real en lo revisado; todas las alertas vistas son ruido, dependen del taller o son recomendaciones.

**Paredes y rendijas (revisado el 3-dic).** Varias separaciones que antes se informaban en estas
piezas eran falsas (0.10, 0.13, 0.19, 0.51, 0.56, 0.635 y 2 mm, entre otras): sus caras no se
miran, son los dos lados de un redondeo, una cara que continúa en otra o un escalón. Los totales
de la tabla de arriba no cambiaron al corregirlo (922 y 151; los límites nuevos son posteriores). Lo que queda es geometría real,
revisada en pantalla en una pieza de cada tipo: una pared de 0.784 mm entre trazos del logotipo grabado
(se repite en siete piezas), el ancho del trazo (3.06 mm; 4.60 mm en CTC-01), una canal de
4.65 mm en FTC-07 y una muesca de 3 mm en FTC-10.

### Cuánto tarda en piezas reales

| Caras | Reglas con varios montajes | Pared mínima exacta | Indicadores silenciosos | Total |
|---|---|---|---|---|
| 125 a 161 | 0.24 a 0.50 s | 0.08 a 0.12 s | 0.6 a 1.3 s | 1.0 a 1.9 s |
| 214 a 269 | 0.33 a 0.40 s | 0.13 a 0.29 s | 0.8 a 1.7 s | 1.3 a 2.3 s |
| 405 | 0.78 s | 0.26 s | 2.9 s | 4.0 s |
| 493 | 1.8 s | 0.63 s | 6.3 s | 8.7 s |

Tres cuartas partes del tiempo de los indicadores se van en medir el ángulo de cada arista
convexa (la búsqueda de filos). Una pasada completa tras cada operación no es instantánea a
partir de unas 150 caras: hay que limitarla a las caras que cambiaron o correrla en segundo plano.

La tabla es del 16-nov. Al repetirla el 3-dic todo salió más lento, también la búsqueda de filos,
cuyo código no cambió (1.1 a 1.9 veces). La pared mínima tardó 0.10 a 0.36 s hasta 405 caras y
1.3 s en la de 493 (antes 0.63 s), y el total de la mayor subió de 8.7 a 15 s. No separé cuánto es
de la máquina y cuánto de la corrección de distancias. El 24-dic, con Fusion 2707.1.38, los totales fueron 1.3 a
2.5 s, 1.6 a 2.8 s, 4.9 s y 10.7 s para los cuatro grupos de la tabla.

## Perfil de máquina y herramientas

**Estado: corrido en Fusion el 3-dic-2026 (demo 12). Los valores del perfil siguen sin
confirmar con un taller.**

`perfiles/haas_referencia.json` describe una fresadora Haas VF-2, un torno Haas TL-1, una fresa
de aluminio de 6 mm, un inserto CCMT 09T304 y tres barras de mandrinar, con la fuente de cada
dato ([docs/bibliografia_manufactura.md](docs/bibliografia_manufactura.md), sección 8). Es una
referencia sin confirmar con un taller real. `demos/perfil.py` lo convierte en reglas:

| Regla | Qué comprueba |
|---|---|
| Umbrales | radio de herramienta y rendija mínima (fresa más chica); envolvente, radio de punta, ancho de ranura y esbeltez según sujeción (torno) |
| `envolvente_de_maquina` | la caja de la pieza entra en los recorridos en alguna orientación recta |
| `alcance_herramienta` | cabe alguna fresa en el rasgo, pero ninguna llega al fondo |
| `alcance_mandrinado` (aviso) | el agujero coaxial se puede taladrar, pero ninguna barra llega al fondo |
| `solo_taladrado` (informativa) | ninguna barra de mandrinar entra en el agujero |
| `esbeltez_recomendada` (aviso) | segundo escalón cuando la pieza va solo en plato |

Sin perfil las reglas usan los mismos umbrales de antes. Sí cambia la medición de separaciones en
todos los procesos: `separacion_minima` informa la menor **de cada tipo**, así que una rendija ya
no oculta una pared delgada en otra parte de la pieza, y aplica las dos correcciones descritas en
"Lo que enseñó sobre la API". Al repetir las demos 07 y 08 las cifras principales no cambiaron;
desaparecieron dos paredes falsas de la 08 y el saliente casi nulo de la 07 ahora se llama escalón.

```bash
python demos/puente.py 12_perfil_maquina.py nist=true
```

| Caso | Sin perfil | Con perfil |
|---|---|---|
| Pared de 0.6 mm y ranura de 0.4 mm | Pared | Pared y rendija (0.4 contra 6 mm) |
| Caja de 25 mm de fondo con radios de 4 mm | Radio interno | Además `alcance_herramienta`: 25 contra 19.99 mm |
| Bloque de 800 mm | Nada | `envolvente_de_maquina`: 800 contra 762 mm |
| Bloque con esquinas exteriores de 0.5 mm | Nada | Nada |
| Dos cajas en diagonal | Pared de 0.566 mm | Igual |
| Soporte base | Nada | Nada |
| Eje base | Operación secundaria | Además `solo_taladrado`: 10 contra 10.5 mm |
| Eje con agujero D14 x 45 | Operación secundaria | Además `alcance_mandrinado`: 45 contra 40 mm |
| Eje solo en plato | Operación secundaria | Además `solo_taladrado` y `esbeltez`: 6 contra 5 |

En las piezas de NIST, cuatro no entran en los recorridos de la VF-2 (CTC-01, 02, 04 y 05) y diez
de once tienen una rendija menor que la fresa de 6 mm; ver el detalle en la sección anterior. Casi
todas son del logotipo grabado, que se haría con otra herramienta. La medición de separaciones
tardó 0.2 a 0.55 s hasta 161 caras y hasta 1.5 s en las de 214 a 493.

Límites: el alcance se estima con la altura del radio o del corte, no desde la cara superior de la
pieza; la envolvente no cuenta sujeción ni longitud de herramienta; el radio de fondo no se revisa;
una regla repite la violación por cada cara. En superficies curvas, si el punto más cercano de dos
caras no las muestra enfrentadas, el par se descarta aunque se miren en otro punto algo más lejano.

## Lo que esta exploración no cubre

- Las tres piezas de la demo 08 las diseñé yo junto con sus errores. Las de NIST son ajenas pero importadas, sin historial: no se pudo probar en ellas ni el rastreo ni las reglas que usan operaciones. Falta una pieza ajena con historial de Fusion.
- De las alertas en piezas de NIST revisé CTC-01 completa y CTC-02 en pantalla; el resto, por tipo y posición. No comparé contra los planos PDF.
- Torneado y FDM usan un eje fijo (husillo en X, construcción en +Z) y solo caras planas para los voladizos; superficies curvas inclinadas no se evalúan.
- El rastreo por sensibilidad mueve solo parámetros de usuario; un modelo sin parámetros con nombre necesitaría mover los de modelo, que son muchos más.
- La ida y vuelta de la demo 09 se hizo por la API. Deshacer sí devuelve la pieza (demo 19), pero se lanzó el comando `UndoCommand`, no Ctrl+Z a mano.
- Los casos de la demo 07 son prismáticos y de pocas caras; la distancia entre caras no adyacentes crece con el cuadrado del número de caras y falta medirla en piezas reales.
- Caras astilla y casi-coincidencia en modelos importados y casi-tangencia no se reprodujeron. El salto de un boceto a la solución espejo sí (demos 09 y 11).
- Las capturas de la demo 11 son de la vista 3D; el "sano" de cada lámina sale de leer por la API el estado de salud del historial, no de una captura de la línea de tiempo.
- Con Fusion 2707.1.23 la demo 07 dio los mismos resultados pero tardó 87 s en vez de 10 s; no investigué por qué.

- Piezas reales: la semilla es prismática, alineada a los ejes, de un cuerpo y 37 caras. Falta medir con cientos o miles de caras.
- Los rayos usan un punto por cara: una cara tapada o delgada solo en parte puede pasar.
- Las reglas usan un eje de herramienta global; las 2 esquinas del socavado muestran que debe evaluarse por dirección de acceso de cada cavidad.
- Editar una operación temprana a mano, cambiar parámetros desde el diálogo y arrastrar el marcador no se probaron con la sonda.
- El hilo principal y las llamadas al modelo de lenguaje.
- Los umbrales de `comun.py` son marcadores de posición, sin fuente.
