# Validación de los 24 límites con fuentes independientes

Fecha de consulta: 22 de diciembre de 2026. Complementa `justificacion_reglas.md` (por qué las reglas
tienen forma de proporción) y `bibliografia_manufactura.md` (fuentes [F], [T] y [M]).

Marcas: **L** leído en la página o el PDF, **R** visto solo en el resumen de un buscador (abrir antes
de citar), **I** inferencia o cálculo propio.

## 1. Resultado

| Estado | Límites | Cuáles |
|---|---|---|
| **Dato o norma**: geometría, catálogo, plano de máquina o norma | 6 | radio mínimo, ancho de ranura, alcance, recorridos, radio de rincón, salida de rosca |
| **Consenso**: al menos dos fuentes independientes, o una más mecánica | 11 | profundidad/ancho, fresa en acabado, pared en metal, altura/espesor, agujero, agujero mínimo, rosca, esbeltez con contrapunto, esbeltez en plato, agujero axial, voladizo |
| **Parcial**: una sola fuente, o las fuentes no coinciden | 5 | profundidad/fresa, radio/profundidad, pared, diámetro mínimo y ancho de ranura en torno |
| **Reemplazar**: es la oferta de un proveedor, no un límite del proceso | 2 | profundidad de ranura exterior, diámetro × largo máximo |

**No son un estándar en sentido estricto.** No se encontró ninguna norma ISO o DIN que fije
proporciones de diseño como profundidad/ancho o espesor de pared. Las normas halladas fijan
herramientas y roscas. Lo defendible es llamarlas *práctica recomendada con consenso documentado*.

## 2. Criterio

Una regla se da por validada si cumple una de estas condiciones:

1. sale de la geometría, de un catálogo, de un plano de máquina o de una norma;
2. coinciden al menos dos fuentes independientes;
3. coincide una fuente con un cálculo de mecánica.

Qué **no** cuenta como independiente:

- **Hubs y Protolabs son la misma empresa.** El sitio de Hubs se presenta como "Protolabs Network
  (formerly Hubs)" [N1] (L). De ahí salían 13 de los 24 límites.
- **Alibre** repite el mismo juego de números que Hubs (4×, 1/3, 10×, 40×, 1.5 y 3×, M6) [N6]. Se
  trata como derivada (I).
- **NPTEL y la Universidad de Florida** citan ambas el manual de Bralla [N4] [N5] (L): cuentan como
  una. NPTEL lo cita en sus tablas, no al pie de cada regla.
- **SolidWorks y eFunda** usan casi la misma frase para el 3:1 [N2] [N3]: cuentan como una (I).

## 3. Fresado

| Límite actual | Fuentes independientes de Hubs/Protolabs | Estado | Qué hacer |
|---|---|---|---|
| Profundidad / ancho ≤ 4 | Xometry: 3 a 5 [N7] (L). SolidWorks: fresa de L/D ≤ 3 [N2] (L). CNCCookbook: 3:1 [N8] (L). Fresas DIN 6527 de Ø6: 18 y 23 mm útiles, L/D de 3 a 3.8 [N9] [N10] (L) | Consenso | Mantener 4 como **aviso**. El límite duro es el alcance de la fresa |
| Profundidad / fresa > 6 | CNCCookbook: 5 en acero, 10 en aluminio, 15 en blandos [N8] (L) | Parcial | Con la fresa del perfil nunca actúa: 6 × 6 = 36 mm y solo alcanza 20. Dejarla como informativa |
| Radio / profundidad ≥ 1/3 | SendCutSend: 1/5 [F2] (L). CNCCookbook: profundidad ≤ 6 × radio, o sea 1/6 [N8] (L). SolidWorks: L/D ≤ 3 equivale a 1/6 (I) | Parcial | 1/3 como **recomendado**, 1/6 como **límite** |
| Radio ≥ radio de la fresa | SolidWorks [N2], eFunda [N3] (L) | Geometría | Mantener |
| Fresa ≤ 1.5 × radio | Sandvik: 1.5 [F3] (L). Xometry y Weinberg: radio = 130 % del de la fresa, equivale a 1.54 [N7] [N11] (L). Autodesk: 80 %, equivale a 1.6 [N12] (R) | Consenso | Con fresa de 6: límite 3 mm, recomendado **4 mm** |
| Pared 0.8 / 0.5 mm | Xometry: 0.794 [N7] (L). RapidDirect, 6061: 0.8 y 0.5 [N13] (L) | Consenso | Mantener |
| Altura / espesor ≤ 8 | SendCutSend: 8 [F2] (L). Xometry: 10 [N14] (L). RapidDirect: 15 como tope sin apoyo [N13] (L). Sandvik: de 15 a 30 exige mecanizado por escalones [N15] (L) | Consenso | **Aviso desde 8, límite en 15** |
| Agujero 4 / 10 × D | NPTEL y Florida: 3 [N4] [N5] (L). SolidWorks: 2.75 [N2] (L). DFMPro: 3 [N16] (L; la página escribe la relación al revés). Xometry: 4, hasta 10 con más costo [N7] (L). CNCCookbook: 4 y 10 [N8] (L). Broca DIN 338 de Ø6: 57 mm útiles, 9.5 × D [N17] (L) | Consenso | Mantener. Citar que hay fuentes más estrictas, de 3 |
| Agujero mínimo 2.5 mm | Xometry: 2.5 [N7] (L). NPTEL: cerca de 3 [N4] (L). SolidWorks: 3 [N2] (L) | Consenso | **Aviso bajo 3, límite 2.5** |
| Rosca 1.5 / 3 × D | CNCCookbook: 1.5 suele bastar [N8] (L). Nord-Lock: 2 en aluminio [N18] (L). Xometry: no más de 2 [N7] (L). Cálculo propio: 1.2 a 1.8 (sección 6) | Consenso | Mínimo 1.5; bajar el recomendado de 3 a **2** en aluminio |
| Ranura ≥ 6 mm | Diámetro de la fresa del perfil | Dato | Leer del perfil |
| Alcance 20 mm | Catálogo Kyocera [M5]: 19.99 mm, L/D 3.3 (L) | Dato | Leer del perfil |
| Recorridos 762 × 406 × 508 | Plano oficial de Haas, `manuales/INDICE.md` (L) | Dato | Leer del perfil. Descontar sujeción y herramienta |

## 4. Torneado

| Límite actual | Fuentes independientes de Hubs/Protolabs | Estado | Qué hacer |
|---|---|---|---|
| Largo / diámetro ≤ 8 con contrapunto | DFMPro: largo total / diámetro mínimo ≤ 8, la misma definición que usa el código [N16] (L). CADEM: 3 a 6, hasta 10 con menos corte [N19] (L). Mecánica: cerca de 10 (I) | Consenso | Mantener 8. Se puede sumar un aviso desde 6 |
| Solo en plato: aviso 3, máximo 5 | CADEM: 3, y hasta 5 con menos corte [N19] (L). Kent [E1] y Ejército de EE. UU. [E2]: 3 (L). 3ERP [N20] y Wevolver [N21]: 3 (L) | Consenso | **La mejor respaldada.** Mantener |
| Pared ≥ 0.5 mm | Ninguna específica de torneado. Xometry: 0.794 para metales en general [N7] (L) | Parcial | 0.8 como aviso, 0.5 como límite |
| Diámetro ≥ 0.76 mm | Ninguna leída. Un torno suizo llega a 0.5 (R) | Parcial | Declararlo límite de un servicio, configurable |
| Ranura ≥ 1.2 mm (0.5 en aluminio) | Tungaloy vende insertos desde 0.33 mm [N22] (L) | Parcial | Es el ancho del inserto: pasarlo al perfil |
| Profundidad de ranura ≤ 24.1 mm | Tungaloy: de 1.8 a 65 mm según el inserto [N22] (L). Protolabs aclara que varía con el ancho [T6] (L) | **Reemplazar** | Usar la profundidad máxima del inserto elegido |
| Radio de rincón ≥ 0.4 mm | NPTEL: ajustarse a los radios de punta normalizados [N4] (L). Código 04 de ISO 1832 = 0.4 mm [N23] (R). Focused on Machining: mínimo 0.2 [N24] (L) | Dato | Leer el radio del inserto |
| Agujero axial ≤ 4 × D | Las de agujero en fresado. NPTEL, mandrinado: 4 a 5 [N4] (L) | Consenso | Mantener |
| Voladizo de barra de acero ≤ 4 × D | Sandvik: 4 [T3]. Seco: 4 [N25]. Mitsubishi: vibra desde 4 a 5 [N26]. Haas: 3 [B1] (todas L) | Consenso | Mantener |
| Salida de rosca ≥ 1.5 filetes | **ISO 4755:1983**: ancho mínimo de 1.5 a 2.0 × paso, máximo 3 × paso [N27] (L) | Norma | Usar la tabla de la norma, no un 1.5 fijo |
| 100 × 228 mm | Es la oferta de Protolabs [T6] (L) | **Reemplazar** | Torno del perfil, TL-1: Ø203 con torreta y sin herramienta, Ø180 con portabarra; recorrido Z de 762, que no es el largo máximo de pieza |

## 5. Normas que sí aplican

| Norma | Qué fija | Regla que respalda |
|---|---|---|
| ISO 4755:1983 | Salidas para rosca métrica exterior | Salida de rosca |
| DIN 76-1:2025-10 (vigente) [N28] | Lo mismo, y además rosca interior | Salida de rosca. De pago, no consultada |
| ISO 1832:2017 | Designación de insertos | Radio de rincón. La muestra pública no incluye la parte del radio |
| DIN 6527 | Dimensiones de fresas de metal duro | Alcance, y de ahí profundidad/ancho. Vista por catálogos |
| DIN 338 | Dimensiones de brocas | Profundidad de agujero. Vista por un catálogo |

Valores de ISO 4755 para pasos usuales (mm):

| Paso | Ancho mínimo g1 | Ancho máximo g2 | Diámetro de la salida |
|---|---|---|---|
| 1 | 1.6 | 3 | d − 1.6 |
| 1.25 | 2 | 3.75 | d − 2 |
| 1.5 | 2.5 | 4.5 | d − 2.3 |
| 1.75 | 3 | 5.25 | d − 2.6 |
| 2 | 3.4 | 6 | d − 3 |

El 1.5 actual es el extremo bajo de la norma: con paso 1.5 pide 2.5 mm y la regla aceptaba 2.25.

## 6. Cálculo propio del largo de rosca (I)

Largo con el que la rosca de aluminio 6061-T6 resiste lo mismo que el tornillo. Se usó una
resistencia a corte de 186 MPa (27 ksi, NASA [N29], L), las tolerancias 6g/6H y la fórmula usual del
área de corte de la rosca interior. No incluye factor de seguridad.

| Tornillo | Clase 8.8 | Clase 10.9 | Clase 12.9 |
|---|---|---|---|
| M6, M8 y M10 | 1.2 × D | 1.5 × D | 1.8 × D |

Así, 1.5 × D cubre la clase 8.8, queda justo en la 10.9, y 2 × D cubre las tres. Pedir 3 × D no aporta
resistencia en estos casos.

## 7. Cómo decirlo en la defensa

> Los umbrales no son una norma ni una elección propia. Los que dependen del equipo se leen de un
> perfil de máquina y herramienta. Los de proporción recogen la práctica recomendada en la que
> coinciden fuentes independientes, y la mecánica de vigas explica su forma. Donde las fuentes
> difieren se usan dos niveles, aviso y límite, y el valor es configurable.

Argumento adicional: **SolidWorks DFMXpress y DFMPro, dos verificadores comerciales, incluyen reglas
del mismo tipo con valores cercanos**: SolidWorks usa 3:1 en fresado y 2.75 en agujeros [N2];
DFMPro, 3 en agujeros y 8 en esbeltez [N16] (L). SolidWorks además permite configurar esos umbrales.

## 8. Lo que falta

- Ningún manual impreso se consultó de primera mano. Bralla se leyó a través de NPTEL y Florida.
  Conviene citar directamente *Design for Manufacturability Handbook* o *Machinery's Handbook*.
- Casi todas las fuentes de consenso son comerciales. Coincidir no equivale a un ensayo.
- Sin segunda fuente: diámetro mínimo de 0.76 mm y pared de 0.5 mm en torneado.
- Quedan por abrir las marcadas R: Autodesk (403), el código de radio de ISO 1832 y el torno suizo.
- No cargaron o negaron el acceso: Misumi, Canadian Metalworking, un estudio de NAIT sobre esbeltez,
  TU Darmstadt (DIN 76) y la guía de Helical.
- **Aplicado al código el 24-dic-2026** (`demos/procesos.py`, `demos/comun.py` y `prototipo/motor/catalogo.py`):
  radio 1/3 y 1/6, fresa ≤ 1.5 × radio, profundidad/ancho como aviso, agujero 4 y 10, pared de torneado 0.8 y
  0.5, y la envolvente del torno del perfil.
- **Aplicado al add-in el 30-dic-2026** (rama `version-3`, probado en Fusion con la demo 23): altura/espesor de pared (8 y
  15), agujero mínimo (3 y 2.5), largo de rosca (1.5 y 2 × D), pared (0.8 y 0.5), profundidad / diámetro de
  fresa (6, como aviso) y los recorridos de la máquina.
- Validados pero todavía sin regla en el código: salida de rosca (tabla de ISO 4755) y profundidad de ranura
  del inserto, las dos de torneado.

## 9. Referencias nuevas

- [N1] Protolabs Network (antes Hubs). <https://www.hubs.com/>
- [N2] SolidWorks 2019, ayuda de DFMXpress: [cavidades](https://help.solidworks.com/2019/English/SolidWorks/dfmxpress/c_rules_mill_deep_pockets_slots.htm), [esquinas](https://help.solidworks.com/2019/english/SolidWorks/dfmxpress/c_rules_mill_sharp_internal_corners.htm), [agujeros](https://help.solidworks.com/2019/english/SolidWorks/dfmxpress/c_rules_drill_depth-to-diameter_ratio.htm)
- [N3] eFunda, "Milling: Design Rules". <https://www.efunda.com/processes/machining/mill_design.cfm>
- [N4] NPTEL (India), curso 107103012, módulo 3, con tablas de J. G. Bralla, *Design for Manufacturability Handbook*, 2.ª ed.: [agujeros](https://archive.nptel.ac.in/content/storage2/courses/107103012/module3/lec3.pdf), [torneado](https://archive.nptel.ac.in/content/storage2/courses/107103012/module3/lec2.pdf)
- [N5] Universidad de Florida, Design Lab, "DFMA Tips". <https://web.mae.ufl.edu/designlab/DFMA%20Tips/DFMA%20Tips.htm>
- [N6] Alibre, "How to design parts for CNC machining". <https://www.alibre.com/?p=10282>
- [N7] Xometry, "10 Tips to Improve Your CAD Designs for CNC Machining". <https://xometry.com/resources/machining/10-tips-improve-cad-cnc-design>
- [N8] CNCCookbook, "CNC Design for Manufacturing (DFM)". <https://s3.amazonaws.com/s3.cnccookbook.com/CCCNCDesignForManufacturingDFM.htm>
- [N9] Hoffmann, GARANT 203480-6, fresa Ø6 DIN 6527. <https://www.hoffmann-group.com/GB/en/houk/p/203480-6>
- [N10] Würth, fresa Ø6 DIN 6527 L, art. 5443301944. <https://eshop.wuerth.de/SC-end-mill-long-optional-four-blade-variable-helix-DIN-6527L-HB-shank-ENDMIL-SP-HPC-DIN6527L-IX-SC-UL-HB-D6/5443301944.sku/en/US/EUR>
- [N11] S. Weinberg, "Design guide for CNC Milling", 2016. <https://mechanical-engineering.com/design-guide-cnc-milling/>
- [N12] Autodesk, "How to Machine Internal Corners Without Breaking Your Tools". <https://www.autodesk.com/products/fusion-360/blog/fusion-360-machine-internal-corners/>
- [N13] RapidDirect, "CNC Thin Wall Machining". <https://www.rapiddirect.com/blog/cnc-thin-wall-machining-guide/>
- [N14] Xometry, "How to Avoid High Costs on Thin Walls". <https://www.xometry.com/resources/machining/cnc-machining-thin-walls/>
- [N15] Sandvik Coromant, "Wing ribs". Reemplaza a [F6], que no había cargado. <https://www.sandvik.coromant.com/en-us/industries/aerospace/aluminium/wing-rib>
- [N16] DFMPro (HCL), guía de mecanizado. <https://dfmpro.com/manufacturing-processes/dfmpro-for-machining/>
- [N17] Metabo, broca DIN 338 de 6 × 93 mm. <https://www.metabo.com/uk/en/accessories/drilling-chiselling/metal-drill-bits/hss-r-ground/hss-g-drill-bit-6x93-mm-627967000.html>
- [N18] Nord-Lock, "Thread engagement in a tapped hole", 2015. <https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-hole/>
- [N19] CADEM, "CNC lathe work holding", 2025. <https://cadem.com/cnc-turning-work-holding-thumb-rules/>
- [N20] 3ERP, "How to Design CNC Turned Parts". <https://www.3erp.com/blog/how-to-design-cnc-turned-parts/>
- [N21] Wevolver, "What Is Swiss Machining?", 2026. <https://www.wevolver.com/article/what-is-swiss-machining-swiss-type-cnc-lathes-explained>
- [N22] Tungaloy, líneas de ranurado. <https://tungaloy.com/us/?p=22350>
- [N23] HH Tools, identificación ISO de insertos. <https://hhtools.nl/content/files/technische%20informatie/iso%20identification.pdf>
- [N24] Focused on Machining, "6 DFM Tips for CNC Turned Parts". <https://www.focusedonmachining.com/blog/6-dfm-tips-for-cnc-turned-parts>
- [N25] Seco Tools, "Overcome the ongoing challenges of long-reach machining". <https://www.secotools.com/article/89275>
- [N26] Mitsubishi Materials, "Tool overhang and L/D". <https://www.mmc-carbide.com/permanent/courses/85/tool-overhand-and-ld.html>
- [N27] ISO 4755:1983, leída en su adopción idéntica IS 1369 (Parte 2):1993. <https://law.resource.org/pub/in/bis/S01/is.1369.2.1993.pdf>. Ficha: <https://www.iso.org/standard/10740.html>
- [N28] DIN 76-1:2025-10. <https://www.din.de/en/getting-involved/standards-committees/dke/publications/wdc-beuth:din21:394715258>
- [N29] H. Rivera-Rosario y J. Powell, NASA/TM-2017-219475. <https://ntrs.nasa.gov/api/citations/20170003491/downloads/20170003491.pdf>
