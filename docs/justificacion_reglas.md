# Justificación de las reglas de fresado y torneado

Fecha: 13 de diciembre de 2026. Responde a la observación del tutor: no basta con citar la fuente
de cada regla; hay que mostrar por qué esas reglas, comparando con otras máquinas y manuales.

Marcas, las mismas de `bibliografia_manufactura.md`: **L** leído en el documento, **R** solo en el
resumen de un buscador, **I** inferencia propia.

## 1. La idea en corto

Las reglas son de dos clases y se justifican de formas distintas.

| Clase | Qué es | Cómo se justifica | Dónde va en el proyecto |
|---|---|---|---|
| **Límites de máquina** | La pieza o la herramienta no cabe o pesa demasiado | Todos los fabricantes comparados publican las mismas magnitudes, con valores distintos | Perfil de máquina (cambia con el taller) |
| **Reglas de relación** | Algo es demasiado esbelto y se flexiona o vibra | Fuentes independientes coinciden en el rango, y la mecánica de vigas explica el porqué | Regla general (con umbral configurable) |

## 2. Límites de máquina: comparación

### 2.1 Fresadoras verticales de 3 ejes

| Magnitud (mm, kg) | Haas VF-2 | DN Solutions DNM 4500 | Okuma GENOS M560-V |
|---|---|---|---|
| Recorridos X / Y / Z | 762 / 406 / 508 | 800 / 450 / 510 | 1050 / 560 / 460 |
| Nariz del husillo a mesa | 102 a 610 | 150 a 660 | 150 a 610 |
| Carga máxima de mesa | 1361 (tercero) | 600 | 900 |
| Diámetro máximo de herramienta | 89 (tercero) | 80; 125 sin vecinas | 90; 125 sin vecinas |
| Largo máximo de herramienta | 279 (R, dudoso) | 300 | 300 |
| Peso máximo de herramienta | 5.4 (tercero) | 8 | 8 |
| Fuente | Plano oficial [V1]; cifras "tercero" de [M1] | Folleto oficial [V2] p. 22 | Folleto oficial [V3] p. 11 |

### 2.2 Tornos

| Magnitud (mm) | Haas TL-1 | Romi C 420 | TRAK TRL 1630 |
|---|---|---|---|
| Volteo sobre bancada | 406 | 430 | 406 |
| Volteo sobre carro | — | 200 | 218 |
| Entre puntos o recorrido Z | 762 (recorrido Z) | 1000 entre puntos; Z 1065 | 762 entre puntos |
| Fuente | Plano oficial [V4] | Catálogo oficial [V5] p. 16 | Anuncios de distribuidores [V6] |

### 2.3 Qué se concluye

Todas las máquinas comparadas acotan las mismas magnitudes: envolvente (recorridos o volteo y
largo) y, en las fresadoras, carga de mesa y diámetro, largo y peso de herramienta. Entonces **la
regla es general y el número es de cada máquina** (I). Eso justifica que el complemento lea un
perfil (`perfiles/haas_referencia.json`) en vez de tener los números escritos en el código.

No se deben confundir: el recorrido no es el tamaño máximo de pieza. Hay que descontar sujeción y
longitud de herramienta.

## 3. Reglas de relación: un mismo patrón

Todas comparan **cuánto sobresale algo** con **cuán grueso es**.

| Regla | Qué se flexiona | Relación |
|---|---|---|
| Profundidad de cavidad frente a ancho | La fresa | profundidad / ancho |
| Radio interno frente a profundidad | La fresa (su diámetro lo limita el radio) | profundidad / radio |
| Agujero taladrado | La broca | profundidad / diámetro |
| Agujero mandrinado | La barra | voladizo / diámetro de barra |
| Eje torneado | La pieza | largo / diámetro |
| Pared alta y delgada | La pared | altura / espesor |

### 3.1 Por qué es esa relación (mecánica de vigas)

Para una barra en voladizo con una fuerza en la punta:

    δ = F·L³ / (3·E·I),   con I = π·D⁴/64   →   δ = 64·F·(L/D)³ / (3·π·E·D)

La flexión crece con el **cubo** de la relación L/D. Pasar de 3×D a 4×D la multiplica por 2.4
(mismo diámetro y misma fuerza). Harvey Tool lo dice igual para fresas: el doble de saliente da
8 veces más flexión y el doble de diámetro, 16 veces menos [H1] (L).

El límite admisible depende entonces de tres cosas: **material** (E), **apoyo** y **dirección de la
fuerza**. Las tres se pueden comprobar contra lo que publican las fuentes.

### 3.2 Comprobación 1: el material

Con la misma flexión permitida, el voladizo crece con E^(1/3). Metal duro (E ≈ 600 GPa) frente a
acero (E ≈ 205 GPa): factor **1.43** (valores de E de referencia, no medidos).

| Fuente | Barra de acero | Barra de metal duro | Razón |
|---|---|---|---|
| Predicción | 4 | 5.7 | 1.43 |
| Sandvik [T3] (L) | 4 | 6 | 1.50 |
| Haas [B1] (L) | 3 | 5 | 1.67 |
| Ingersoll [B2] (R) | 3 (4 si es muy estable) | 6 | 1.5 a 2 |

Los valores de acero varían entre 3 y 4 según el fabricante, pero el salto a metal duro es del
orden que predice la teoría (I).

### 3.3 Comprobación 2: el apoyo

**Eje torneado.** Sin apoyo, dos manuales independientes dan el mismo número:

- Manual de tornos Kent USA ML, p. 4: apoyar el material que sobresalga más de tres veces su
  diámetro [E1] (L).
- Ejército de EE. UU., TC 9-524, p. 7-30: la misma regla, con luneta o contrapunto [E2] (L).
- *Lathe Mastery Wiki*: 3×D, máximo 5×D en materiales blandos [T1] (L).

Con contrapunto la viga pasa de empotrada-libre a empotrada-apoyada. La flexión máxima baja de
F·L³/(3·E·I) a cerca de F·L³/(102·E·I), así que el largo admisible crece **3.2 veces**: 3×D pasa a
cerca de **10×D** (I). El umbral de 8 con contrapunto del perfil queda dentro, del lado seguro.

**Pared delgada.** SendCutSend da 4× el espesor para una pared aislada y 10× para una apoyada [F2]
(L). El apoyo multiplica el límite por 2.5, el mismo tipo de salto que en el eje (I).

### 3.4 Comprobación 3: dirección de la fuerza

| Operación | Fuerza principal | Relación usual | Fuentes |
|---|---|---|---|
| Fresado | Lateral | 3 a 4 × D | Hubs: filo típico de 3 a 4 × D [F1] (L); Sandvik: desde 4 × D aparece vibración en voladizos largos [V7] (L) |
| Mandrinado | Lateral, un filo, barra sujeta rígida | 3 a 6 × D según barra | tabla 3.2 |
| Taladrado | Axial, centrada | 4 × D recomendado, 10 × habitual | Hubs [F1] (L); brocas de catálogo 3×, 5× y 8×D [D1] (R) |

El taladrado admite más porque la broca casi no recibe carga lateral; ahí limita la evacuación de
viruta (I).

## 4. Aplicación a cada regla del código

| Regla del código o del perfil | Valor actual | Justificación | Veredicto |
|---|---|---|---|
| Profundidad / ancho de cavidad | 4 | La fresa que entra tiene D ≤ ancho, así que L/D ≥ profundidad/ancho; con L/D máximo de 3 a 4, sale 4 | **Bien justificada** |
| Radio ≥ profundidad / 3 | 1/3 | Con fresa de L/D = k, R ≥ profundidad/(2k). Con k = 3 a 4 el límite físico es profundidad/6 a /8. Hubs recomienda /3 [F1] | **Recomendación, no límite**: usar aviso en /3 y violación en /6 |
| Agujero profundo | 4 (límite 10) | Coincide con Hubs recomendado y habitual [F1] | Justificada |
| Mandrinado | 4 × barra | Voladizo de barra de acero [T3]; 6 si es de metal duro | Justificada; el material de la barra va en el perfil |
| Esbeltez con contrapunto | 8 | Teoría: hasta cerca de 10; guías comerciales: 8 | Justificada |
| Esbeltez solo con plato | aviso 3, violación 5 | Dos manuales dan 3; 5 es el máximo de [T1] | **Bien justificada** |
| Pared mínima | 0.8 fresado, 0.5 torno | Mínimos de servicios [F1] [T6]; la rigidez depende de espesor³ | Solo empírica. Falta añadir altura/espesor (aviso desde 4, pared aislada) |
| Radio de punta en torno | 0.4 | Es el del inserto CCMT 09T304 del perfil [M6] | Válida como dato de herramienta, no como regla general |
| Grabado | 1.5 mm y 0.005 | Ninguna fuente; [F4] habla de 0.3 mm de profundidad | **Sin respaldo**: quitar o declarar convención propia |

**Aplicado al código el 24-dic-2026**: radio con aviso en /3 y violación en /6, profundidad/ancho como aviso, y
el grabado declarado como convención propia. Falta la regla altura/espesor.

Comprobación cruzada con la herramienta del perfil (Kyocera Ø6, alcance 19.99 mm): L/D = 3.3,
dentro del rango de 3 a 4. Con ella el fondo máximo es 20 mm y el radio mínimo 3 mm, es decir
profundidad/radio de 6.7, coherente con el límite de la tabla (I).

## 5. Lo que esta justificación no demuestra

- La mecánica de vigas explica la **forma** de la regla (una relación L/D) y cómo cambia con
  material y apoyo. **No fija el número absoluto**: eso depende de la flexión que se tolere, de la
  fuerza de corte y del acabado. El número sale de la práctica publicada.
- El modelo es de viga ideal y estática. No cubre vibración (que también pide relaciones bajas).
- Los manuales de máquina no traen reglas de diseño. En los de Haas, una búsqueda por palabras
  clave no halló ninguna; las reglas de relación vienen de manuales de torno genéricos, fabricantes
  de herramientas y servicios de mecanizado.
- No se comprobó con ensayos propios. Una validación simple: mecanizar o simular una misma cavidad
  a 3×, 4× y 6× y medir el error de cota.
- Para la defensa conviene sumar un libro de referencia (Machinery's Handbook o un texto de
  manufactura, como Kalpakjian), no consultado aquí.

## 6. Fuentes nuevas

Las marcadas [F], [T] y [M] están en `bibliografia_manufactura.md`.

- [V1] Haas, plano de la VF-2. `manuales/INDICE.md`
- [V2] DN Solutions, folleto DNM series 4.ª generación. <https://images.machineryhouse.com.au/products/M8415/PDF/DNM%20Series%20_4th%20Gen._%20_7__1731027798.pdf>
- [V3] Okuma, folleto GENOS M series. <https://www.okuma.com/files/documents/genos_m_e__a___17__300_mar2020.pdf>
- [V4] Haas, plano del TL-1. `manuales/INDICE.md`
- [V5] Romi, catálogo de la serie C. <https://www.romi.com/wp-content/uploads/2016/02/cat_romi_c_in_ap-01_032026_low.pdf>
- [V6] TRAK TRL 1630, anuncios de equipo usado (R). <https://www.machinetools.com/en/for-sale/725036-prototrak-1630-cnc-lathes/spec_sheet>
- [V7] Sandvik Coromant, "Long overhangs, considerations". <https://www.sandvik.coromant.com/en-us/knowledge/machine-tooling-solutions/tooling-considerations/long-overhangs>
- [E1] Kent USA, manual de los tornos ML-1740/2080. <https://kentusa.com/wp-content/uploads/2018/12/Kent-USA-ML-1740-2080-Lathe-Manual-1.pdf>
- [E2] US Army, TC 9-524, capítulo 7 (copia de Carnegie Mellon). <https://uhv.cheme.cmu.edu/procedures/machining/ch7.pdf>
- [B1] Haas, "Boring recommendations, tool overhang". <https://www.haascnc.com/content/dam/haascnc/ecommerce-assets/linedrawings/lathe_tooling/id_toolholding/Carbide%20vs%20Steel%20Boring%20Bars.pdf>
- [B2] Ingersoll, barras antivibratorias (R). <https://ssl.ingersoll-imc.com/resources/pdf/new-337-4-t-absorber.pdf>
- [H1] Harvey Performance, "How to optimize results while machining with miniature end mills". <https://www.harveyperformance.com/in-the-loupe/how-to-optimize-results-while-machining-with-miniature-end-mills/>
- [D1] Fraisa, catálogo de brocas de metal duro (R). <https://www.fraisa.com/assets/media/blaetterkatalog/2026/bt/en/325/>
