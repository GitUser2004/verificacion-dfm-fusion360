# Errores silenciosos: capturas

Generadas con `demos/11_capturas_silenciosos.py` y rotuladas con `capturas/anotar.py`. En rojo, las caras del defecto; las líneas de espesor cero van marcadas con un tubo rojo. "Fusion" es lo que reporta el historial; "Medido" es lo que calculan los indicadores propios.

## 1. Pared de 0.001 mm entre dos cajas

Las dos cajas quedan separadas por una pared de una micra (rojo). Fusion lo da por sano.

![Pared de 0.001 mm entre dos cajas](01_pared_micra.png)

## 2. Suelo de 0.001 mm en una caja ciega

La caja parece pasante, pero le queda un suelo de una micra contra la cara inferior.

![Suelo de 0.001 mm en una caja ciega](02_suelo_micra.png)

## 3. Caja de 0.001 mm de ancho

Queda una rendija de una micra: ninguna herramienta entra ahí.

![Caja de 0.001 mm de ancho](03_rendija_micra.png)

## 4. Agujero tangente a la cara exterior

El agujero toca la cara exterior en una línea (tubo rojo): espesor cero, una arista compartida por cuatro caras.

![Agujero tangente a la cara exterior](04_agujero_tangente.png)

## 5. Dos agujeros tangentes entre sí

Los dos agujeros se tocan en una línea (tubo rojo): espesor cero, una arista compartida por cuatro caras.

![Dos agujeros tangentes entre sí](05_agujeros_tangentes.png)

## 6. Tapa apoyada solo en el borde de la caja

La tapa mide lo mismo que la caja: tapa y bloque se unen solo por cuatro aristas de espesor cero (tubos rojos).

![Tapa apoyada solo en el borde de la caja](06_tapa_en_el_borde.png)

## 7. Vacío interno cerrado

La tapa cierra la caja: queda una cavidad sellada (rojo) imposible de mecanizar.

![Vacío interno cerrado](07_vacio_interno.png)

## 8. Filo de 29° al romper la cara exterior

El agujero corta el borde y deja dos filos de 29° de material (rojo).

![Filo de 29° al romper la cara exterior](08_filo.png)

## 9. Ranura que parte la pieza en dos

La ranura llega al fondo y el diseño queda en dos cuerpos sueltos (uno en rojo).

![Ranura que parte la pieza en dos](09_pieza_partida.png)

## 10. Operación que no hace nada

El saliente se extruye hacia dentro: la operación sigue en el historial, sana, y no cambia nada.

![Operación que no hace nada](10_sin_efecto.png)

## 11. Pared 0: las dos cajas se funden

Con pared 0 las dos cajas son una. La geometría es válida; solo se nota comparando.

![Pared 0: las dos cajas se funden](11_pared_desaparece.png)

## 12. Cota negativa aceptada

El parámetro dice -2 mm y la caja sale igual que con +2 mm.

![Cota negativa aceptada](12_cota_negativa.png)

## 13. Redondeo de 30 mm en una pieza de 40 mm

Un radio mayor que media pieza cambia la forma y borra caras; Fusion recién falla a 45 mm.

![Redondeo de 30 mm en una pieza de 40 mm](13_redondeo_excesivo.png)

## 14. El parámetro vuelve a su valor y la pieza no

Vista en corte por el eje. Mismo valor del parámetro: el boceto resolvió al otro lado del eje y la ranura de salida quedó enterrada como un anillo hueco (rojo). El boceto sigue "totalmente restringido".

![El parámetro vuelve a su valor y la pieza no](14_boceto_espejo.png)
