# Fresado de 3 ejes, torneado y violaciones silenciosas: revisión de fuentes

Fecha de consulta: 2 de diciembre de 2026. Alcance acordado: aluminio 6061/7075, sin máquina
definida, torneado con el mismo peso que fresado, solo fuentes públicas.

## 1. Cómo leer este documento

Cada dato lleva una marca de cuánto se puede confiar en él:

| Marca | Significa |
|---|---|
| **L** | La página o el PDF se abrió y el dato está ahí |
| **R** | Solo aparece en el resumen de un buscador; abrir la fuente antes de citarlo |
| **I** | Inferencia mía a partir de las fuentes o del código; no la afirma nadie más |

Una **violación silenciosa** es un modelo que Fusion marca como sano y que aun así no se puede
fabricar bien. La bibliografía permite separar tres clases, que conviene no mezclar:

| Clase | Ejemplo | Tratamiento |
|---|---|---|
| A. Geometría degenerada | pared de 0.001 mm, espesor cero, vacío interno, pieza partida | Violación en cualquier proceso |
| B. Geometría válida que la herramienta no puede hacer | esquina interna viva, ranura más angosta que la fresa, cara sin acceso | Violación del proceso elegido |
| C. Fabricable pero con riesgo | pared alta y delgada, cavidad profunda, eje esbelto | Aviso, con umbral configurable |

La clase **I**, mía: la división en A, B y C es una propuesta, no una taxonomía publicada.

## 2. Fresado de 3 ejes

### 2.1 Radio interno (vertical)

| Límite | Fuente | Marca |
|---|---|---|
| Radio ≥ 1/3 de la profundidad de la cavidad (recomendado) | [F1] | L |
| Radio ≥ el mayor entre el radio de la fresa y 1/5 de la altura de pared (6061) | [F2] | L |
| En acabado, diámetro de fresa ≤ 1.5 × radio de la pieza (radio 10 mm → fresa ≤ 15 mm) | [F3] | L |
| En desbaste, radio programado de 50 % del diámetro | [F3] | L |
| Radio interno mínimo de 1.587 mm; hueco mecanizado mínimo de 3.175 mm (servicio, 6061) | [F2] | L |
| Radio de fondo: 0.5 mm, 1 mm o sin radio (recomendado) | [F1] | L |

Relación con lo silencioso: la regla actual acepta un radio igual al de la fresa (3 mm con fresa de
6 mm). Según [F3] ese caso queda fuera del acabado recomendado, que pediría radio ≥ 4 mm (I:
despeje de la relación 1.5). Es un buen candidato a **aviso**.

### 2.2 Cavidades y ranuras

| Límite | Fuente | Marca |
|---|---|---|
| Profundidad ≤ 4 × ancho (recomendado) | [F1] | L |
| "Profunda" si supera 6 × diámetro de la fresa | [F1] | L |
| Longitud de corte típica de una fresa: 3 a 4 × diámetro | [F1] | L |
| Profundidad máxima fresada de 50.8 mm por cada lado (límite de un servicio) | [F4] | L |
| Ranurado trocoidal: fresa ≤ 70 % del ancho de la ranura | [F5] | L |
| Ranurado a diámetro completo: profundidad axial reducida a cerca de 70 % del filo | [F5] | L |

Relación con lo silencioso: el código compara profundidad con **ancho**, no con el **diámetro de la
fresa** ni con su longitud útil. Una cavidad ancha y de 60 mm de fondo pasa aunque la herramienta
no llegue (I). Regli y colaboradores [F9] ya describen que la distancia entre las paredes de un
perfil fija un límite superior al tamaño de fresa (L).

### 2.3 Paredes delgadas

| Límite | Fuente | Marca |
|---|---|---|
| Metales: 0.8 mm recomendado, 0.5 mm posible | [F1] | L |
| 6061: espesor ≥ 1/8 de la altura de la pared | [F2] | L |
| Pared aislada: mal acabado desde altura = 4 × espesor; pared apoyada: hasta 10 × | [F2] | L |
| Elementos de más de 0.51 mm (recomendación de un servicio) | [F4] | L |
| Mecanizado por escalones de apoyo cuando altura:espesor está entre 15:1 y 30:1 | [F6] | R (la página no cargó) |
| EN AW-7075A: pared ≥ 1.5 mm para la profundidad axial ensayada; 1 mm fue la más inestable | [F7] | R (la página devolvió 403) |

Relación con lo silencioso: el código solo mira el espesor. Una pared de 1 mm y 30 mm de alto pasa
con relación 30:1 (I). La relación altura/espesor es la regla que falta.

Se revisó además un ensayo de pared delgada en AA7075 [F8] (L): estudia dinámica y tensiones
residuales y **no** fija un espesor mínimo.

### 2.4 Agujeros y roscas

| Límite | Fuente | Marca |
|---|---|---|
| Profundidad de agujero: 4 × D recomendado, 10 × típico, 40 × con broca especial | [F1] | L |
| 6061: hasta 8 × D en agujeros de hasta 12.7 mm; 4 × D por encima | [F2] | L |
| Diámetro mínimo: 2.5 mm recomendado | [F1] | L |
| Punta de broca de 135°: un agujero ciego taladrado no tiene fondo plano | [F1] | L |
| Broca de metal duro en superficie inclinada: hasta 10° con avance al 30 %; más, no recomendado | [F10] | L |
| Broca de plaquitas, entrada inclinada: 15° (4–5 × D), 10° (6–7 × D) | [F10] | L |
| Agujeros cruzados, broca de metal duro y profundidad < 12 × D: avance al 25 % en el cruce | [F10] | L |
| Rosca: mínimo 1.5 × D, recomendado 3 × D | [F1] | L |
| Agujero ciego roscado menor que M6: 1.5 × D sin rosca en el fondo | [F1] | L |

Relación con lo silencioso (I, ninguno probado todavía en Fusion): fondo plano en un agujero
ciego, entrada de broca sobre cara inclinada, cruce de dos agujeros y profundidad insuficiente bajo
la rosca son geometrías que un modelo puede contener sin ningún error.

### 2.5 Acceso, montajes y grabados

- Baltadouros, Lauwers y Duflou [F11] (L, preimpresión de CIRP) lanzan rayos en seis direcciones,
  descartan las que exceden la longitud útil de herramienta, excluyen las caras de la caja
  envolvente como caras de sujeción y eligen los montajes con una cobertura voraz.
- **Esto es muy parecido a `revisar_fresado_multieje`.** Hay que citarlo y no presentar ese método
  como aporte propio (I). A tu código le faltan el límite de longitud de herramienta y las caras de
  sujeción. A favor del proyecto: ellos trabajan sobre mallas de archivos exportados, sin
  historial ni rastreo hasta el parámetro (I).
- Regli y colaboradores [F9] (L) definen la accesibilidad con el volumen de la parte no cortante
  de la máquina, que un rayo por cara no representa (esto último, I).
- Grabado en metal blando: ancho mínimo 0.457 mm y profundidad 0.3 mm [F4] (L; que el aluminio
  entre en "metal blando" lo deduzco del agrupamiento de la página). Es un punto de partida para el
  filtro de grabados, pero no respalda el umbral actual de 1.5 mm.

## 3. Torneado

### 3.1 Esbeltez

| Límite | Fuente | Marca |
|---|---|---|
| Largo sin apoyo ≤ 3 × D (conservador, acero) | [T1] | L |
| Máximo 5 × D, solo aluminio y materiales blandos, pasadas de acabado ligeras | [T1] | L |
| Hasta 2:1 "normalmente aceptable" con la pieza apoyada en un extremo (torneado de piezas duras) | [T2] | L |

[T1] es un libro abierto sin autor visible: sirve de referencia secundaria, no de manual.
El código usa 8 sin decir cómo se sujeta la pieza. Propuesta (I): añadir la sujeción como dato.
Sin contrapunto, aviso sobre 3 y violación sobre 5. El valor de 8 con contrapunto sigue apoyado
solo en guías comerciales.

### 3.2 Mandrinado y ranuras interiores

Voladizo máximo, en diámetros de la barra [T3] (L):

| Barra | Torneado | Ranurado | Roscado |
|---|---|---|---|
| Acero | 4 | 3 | 3 |
| Metal duro | 6 | 5 | 5 |
| Acero antivibratoria | 7 a 10 | 5 | 5 |
| Antivibratoria reforzada | 14 | 7 | 7 |

Las páginas de Sandvik no coinciden en la fila de acero antivibratoria ([T3] y [T4]); revisar el
catálogo de la barra concreta.

El código aplica 4 × D a todo agujero axial, un valor tomado de taladrado. Para un diámetro
mandrinado corresponde el voladizo de la barra, cuyo diámetro es menor que el del agujero (I).

### 3.3 Punta de la herramienta y paredes

| Límite | Fuente | Marca |
|---|---|---|
| Mandrinado: profundidad de pasada ≥ 2/3 del radio de punta; evitar menos de 1/3 | [T5] | L |
| Control de viruta y piezas con vibración: profundidad mayor que el radio de punta | [T2], [T4] | L |
| Avance mínimo de 25 % del radio de punta | [T4] | L |
| Ejemplo de tubo vibratorio en una pasada: pared final de 0.7 mm | [T2] | L |
| Pared mínima 0.51 mm: más delgada normalmente no sobrevive | [T6] | L |

Ninguna fuente abierta fija un radio mínimo de rincón de hombro. El 0.4 mm del código **sigue sin
fuente** como límite geométrico.

### 3.4 Ranuras, roscas y envolvente

| Límite | Fuente | Marca |
|---|---|---|
| Ranura exterior: ancho ≥ 1.2 mm; **0.5 mm en aluminio y latón** | [T6] | L |
| Profundidad máxima de ranura exterior: 24.1 mm, según el ancho | [T6] | L |
| Ranuras interiores no admitidas (límite del servicio, no del proceso) | [T6] | L |
| Agujero axial ≥ 1 mm; radial ≥ 1 mm en aluminio | [T6] | L |
| Salida de rosca exterior: ≥ 1.5 filetes de largo y diámetro ≥ 0.38 mm menor que el interior | [T7] | L (enciclopedia) |
| Salida de rosca interior métrica: DIN 76-1 (norma de pago, no consultada) | — | R |

Con aluminio como material, el código es más estricto de lo que dice su propia fuente: usa 1.2 mm
de ancho de ranura en vez de 0.5 mm.

## 4. Violaciones silenciosas frente a la bibliografía

| Violación silenciosa | Consecuencia al fabricar | Clase | Estado en el código |
|---|---|---|---|
| Pared de micras (demos 07 y 08) | Se rompe o vibra [F1] [T6] | A | Se detecta |
| Rendija o ranura más angosta que la fresa | Ninguna herramienta entra [F2] | B | **No se revisa en fresado** |
| Esquina interna viva | La fresa deja radio [F3] | B | Se detecta |
| Radio igual al de la fresa | Vibración en la esquina [F3] | C | Pasa |
| Agujeros tangentes al borde (aristas no variedad) | Material de espesor cero | A | Lo ven los indicadores, **no las reglas de proceso** |
| Vacío interno cerrado | Sin acceso | A | Lo ven los indicadores; las reglas dependen del caso |
| Pared alta y delgada | Deflexión y vibración [F2] [F6] | C | **Falta** |
| Cavidad más honda que la fresa | No se alcanza el fondo [F1] [F9] [F11] | B | **Falta** |
| Fondo plano en agujero ciego, broca inclinada, agujeros cruzados | Otra herramienta o avance reducido [F1] [F10] | B / C | **Falta** |
| Rosca sin salida en el fondo o en el hombro | El macho o la plaquita no llegan [F1] [T7] | B | **Falta** |
| Eje esbelto sin apoyo | Flexión y vibración [T1] | C | Umbral sin sujeción |

### Dos huecos hallados al contrastar el código (I, deducidos de leerlo)

Estado posterior: el segundo se corrigió en `separacion_minima`; el primero solo queda cubierto
al usar un perfil de máquina. Comprobado en Fusion el 3 de diciembre de 2026 (demo 12): una pieza
con pared de 0.6 mm y ranura de 0.4 mm informa la pared sin perfil, y las dos con perfil. Esa
corrida destapó además dos falsos positivos de la medición, ya corregidos (ver "Lo que enseñó
sobre la API" en el README).

1. En `procesos.py`, `revisar_separaciones` solo informa una rendija si el proceso define
   `rendija_min_mm`, y fresado y torneado no lo definen.
2. `separacion_minima` devuelve **una sola** separación, la menor. Si la menor es una rendija, una
   pared delgada en otro lugar de la pieza queda sin informar en esos dos procesos.

## 5. Prioridad propuesta

1. Corregir los dos huecos de la sección 4 y reproducirlos con una pieza semilla.
2. Ancho mínimo de ranura contra diámetro de fresa, y profundidad contra longitud útil.
3. Relación altura/espesor de pared, como aviso.
4. Biblioteca de herramientas como dato de entrada (diámetro, longitud útil, radio de punta). Casi
   todos los límites anteriores dependen de ella.
5. Sujeción en torneado y ranura mínima según material.
6. Agujeros y roscas.

## 6. Lo que no se encontró o no se pudo leer

- Un espesor mínimo de **fondo** de cavidad: ninguna fuente leída lo da.
- Un valor de deflexión admisible o de voladizo de fresa en aluminio respaldado por un manual.
- La tesis de relación altura/espesor en 7075 con arbitraje: [F7] devolvió 403.
- La guía de mecanizado de Helical (archivo demasiado grande) y la nota de Canadian Metalworking
  sobre piezas largas (403).
- Machinery's Handbook y las normas DIN/ISO son de pago y no se consultaron. Para la defensa
  conviene respaldar los umbrales centrales con un manual de biblioteca.
- Casi todo lo numérico viene de fabricantes de herramientas y servicios de mecanizado. Son límites
  prácticos de cada empresa, no normas.

## 7. Referencias

### Fresado

- [F1] Protolabs Network (Hubs), "How to design parts for CNC machining". <https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/>
- [F2] SendCutSend, "CNC Machining Design Guidelines". <https://sendcutsend.com/guidelines/cnc-machining/>
- [F3] Sandvik Coromant, "Milling inside corners". <https://www.sandvik.coromant.com/en-us/knowledge/milling/milling-inside-corners>
- [F4] Protolabs, "Design Guidelines: CNC Milling". <https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/>
- [F5] Sandvik Coromant, "Groove or slot milling". <https://www.sandvik.coromant.com/en-us/knowledge/milling/groove-or-slot-milling>
- [F6] Sandvik Coromant, "Wing rib" (aluminio aeronáutico). <https://www.sandvik.coromant.com/en-us/industry-solutions/aerospace/aluminium/wing-rib>
- [F7] "Classification of deflections of thin-walled elements made of EN AW-7075A aluminum alloy during milling". <https://www.researchgate.net/publication/376047429>
- [F8] D. Shu y S. S. A. Shah, "Symmetry-aware simulation and experimental study of thin-wall AA7075 end milling", *Symmetry*, vol. 18, n.º 1, art. 74, 2026. <https://doi.org/10.3390/sym18010074>
- [F9] W. C. Regli, S. K. Gupta y D. S. Nau, "Feature recognition for manufacturability analysis", *ASME Computers in Engineering Conf.*, 1994, pp. 93–104. <https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=821984>
- [F10] Sandvik Coromant, "Irregular surface drilling". <https://sandvik.coromant.com/en-gb/knowledge/drilling/irregular-surface-drilling>
- [F11] S. Baltadouros, B. Lauwers y J. Duflou, "Hemispherical ray-casting analysis for milling configuration classification and machinability assessment", preimpresión (Procedia CIRP), 2026. <https://arxiv.org/pdf/2609.05467>

### Torneado

- [T1] *The Lathe Mastery Wiki Book*, "Supporting your work: tail support and steady rests". <https://jonilsson.github.io/lathe-mastery-wikibook/04-fundamental-operations/04-supporting-work>
- [T2] Sandvik Coromant, "How to achieve good component quality in turning". <https://www.sandvik.coromant.com/en-us/knowledge/general-turning/how-to-achieve-good-component-quality-in-turning>
- [T3] Sandvik Coromant, "Turning tool set-up". <https://sandvik.coromant.com/en-us/knowledge/general-turning/tool-set-up>
- [T4] Sandvik Coromant, "Turning application guide (Silent Tools)". <https://www.sandvik.coromant.com/en-us/turning-appl-guide>
- [T5] Sandvik Coromant, "How to apply boring". <https://www.sandvik.coromant.com/en-us/knowledge/boring/how-to-apply-boring>
- [T6] Protolabs, "Design Guidelines: CNC Turning". <https://www.protolabs.com/services/cnc-machining/cnc-turning/design-guidelines/>
- [T7] Wikipedia, "Undercut (turning)". <https://en.wikipedia.org/wiki/Undercut_(turning)>

## 8. Máquinas y herramientas de referencia

Consulta del 3 de diciembre de 2026. Mismas marcas L, R e I.

### 8.1 Cómo se eligieron, y qué no se pudo demostrar

Se propone **Haas VF-2** (fresadora vertical de 3 ejes) y **Haas TL-1** (torno de taller con
edición educativa) porque son los modelos de los que apareció más documentación pública.

- No se encontraron cifras de ventas independientes. **No está demostrado que sean los más
  vendidos.** Haas presenta el TL-1 y el ST-10 como los más populares de sus series (R,
  afirmación del propio fabricante).
- El sitio de Haas respondió 403 a la lectura automática. Las cifras de abajo salen de terceros o
  del resumen del buscador; hay que confirmarlas en la ficha oficial abierta en un navegador.
- No se encontró distribuidor de Haas en Bolivia ni evidencia de estas máquinas en la UCB (R).

### 8.2 Fresadora Haas VF-2

| Dato | Valor | Fuente | Marca |
|---|---|---|---|
| Recorridos X / Y / Z | 762 / 406 / 508 mm | [M1] | L |
| Mesa y carga máxima | 914 × 356 mm; 1 361 kg | [M1] | L |
| Husillo | cono 40; 8 100 rpm; 22.4 kW | [M1] | L |
| Cambiador | 20 herramientas | [M1] | L |
| Diámetro y peso máximo de herramienta | 89 mm; 5.4 kg | [M1] | L |
| Distancia nariz del husillo a mesa | 102 a 610 mm | [M1] | L |
| Longitud máxima de herramienta | 279 mm desde la línea de calibre | [M2] | R, dudoso: puede ser otra variante |

### 8.3 Torno Haas TL-1

| Dato | Valor | Fuente | Marca |
|---|---|---|---|
| Plato | 203 mm, 3 mordazas | [M3] | L |
| Volteo sobre bancada / carro | 406 mm / 241 a 279 mm | [M3] | L |
| Diámetro y largo máximo de torneado | 406 y 762 mm | [M3] | L |
| Diámetro máximo con torreta de 4 estaciones | 203 mm | [M4] | R |
| Husillo | 2 000 rpm; 10 hp; A2-5; paso de 58 mm | [M3] | L |
| Contrapunto | manual | [M3] | L |
| Otras versiones | 1 800 rpm y 7.5 kW; o 2 000 rpm, 12 hp, A2-6, paso de 76 mm | [M4] | R |

[M3] es un anuncio de una máquina usada de 2014 que advierte que sus cifras son aproximadas. El
manual del TL-1 y el de la serie VF existen en línea según el buscador (R), pero no se abrieron.

### 8.4 Herramientas

| Herramienta | Datos | Fuente | Marca |
|---|---|---|---|
| Fresa Kyocera SGS 44769, serie 43ML, aluminio | Ø6 mm; filo 10 mm; alcance 20 mm; cuello 5.49 mm; largo total 63 mm; 3 filos; radio de punta 0.5 mm | [M5] | L |
| Inserto CCMT 09T304 | radio de punta 0.4 mm | [M6] | R |
| Barra de mandrinar de acero SCLCR 06, mango 8 a 10 mm | agujero mínimo de 10 a 13 mm según catálogo | [M7] | R |
| La misma familia, mango 12 mm | agujero mínimo de 14 a 16 mm | [M7] | R |

La fresa es un ejemplo representativo con ficha completa, no la más vendida.

### 8.5 Qué cambia en las reglas (todo I)

| Regla | Hoy | Con estas referencias |
|---|---|---|
| Envolvente de fresado | no existe | pieza dentro de 762 × 406 × 508 mm, sin contar sujeción |
| Alcance de la fresa Ø6 | no existe | aviso si una cavidad o ranura que pide Ø6 supera 20 mm de fondo |
| Radio de fondo | no se revisa | la fresa elegida deja 0.5 mm; un fondo de arista viva pide fresa plana |
| Envolvente de torneado | 100.33 × 228.6 mm (un servicio) | 406 × 762 mm; 203 mm de diámetro con torreta |
| Agujero mandrinado | 4 × diámetro del agujero | con barra de acero de 8 mm: agujero ≥ 10 a 13 mm y fondo ≤ 32 mm (4 × 8, [T3]) |
| Radio de punta en torno | 0.4 mm sin fuente | 0.4 mm como propiedad del inserto elegido, no como regla general |

Con la envolvente de la VF-2, cuatro piezas de NIST superan los recorridos en orientación alineada
con los ejes (medido en Fusion, demo 12): CTC-01 (800 × 450 × 150 mm), CTC-02 (860 × 680 × 400 mm),
CTC-04 (780 × 500 × 130.6 mm) y CTC-05 (558.8 × 527.05 × 482.6 mm).

La forma práctica de usarlo es un perfil de máquina y herramientas que el complemento lea como
configuración, para cambiarlo cuando se conozca el taller real. Ese perfil ya existe en
`perfiles/haas_referencia.json` (reglas en `demos/perfil.py`), corrido en Fusion el 3 de diciembre
de 2026 sobre piezas de respuesta conocida (resultados en el README, "Perfil de máquina y
herramientas"). Sus valores siguen sin confirmar con un taller. El radio de fondo de la tabla no
quedó implementado.

### 8.6 Referencias de esta sección

- [M1] Machine Tool Index, "Haas VF-2 specs". <https://machinetoolindex.com/machines/haas-vf-2>
- [M2] "VF-2-I specification" (copia en Scribd). <https://www.scribd.com/document/744591716/VF-2-I-Specification>
- [M3] MachineStation, "Haas TL-1" (anuncio de máquina usada). <https://www.machinestation.us/product/haas-tl-1/>
- [M4] Haas Automation, "TL-1". <https://www.haascnc.com/machines/lathes/toolroom-lathe/models/tl-1.html>
- [M5] Kyocera SGS, fresa 44769. <https://www.kyocera-sgstool.com/products/6-00mm-dia-3-flute-corner-radius-end-mill-44769>
- [M6] NTK Cutting Tools, catálogo de barras de mandrinar. <https://www.ntkcuttingtools.com/th/media/download/catalog/pdf/zm3_boring.pdf>
- [M7] Misumi, tabla de barras S-SCLCR. <https://my.c.misumi-ec.com/book/SED1_ENG_T01/pdf/0304.pdf>; Butler Bros, S08K SCLCR-06. <https://shop.butlerbros.com/catalogue/product/1403912>
