# 10. Operación que no hace nada

## Bloque de prueba (demo 11) (silencioso)

El saliente se extruye hacia dentro: la operación sigue en el historial, sana, y no cambia nada.

![Bloque de prueba (demo 11)](bloque.png)

## Eje torneado (avisa)

Con profundidad negativa el plano del chavetero queda fuera del eje y la operación no corta nada. En esta pieza Fusion sí avisa ("No target body"): no es silencioso.

![Eje torneado](eje_torneado.png)

## Soporte fresado (avisa)

Con profundidad negativa la caja se extruye hacia arriba, fuera de la placa. Fusion sí avisa: "No target body" en la caja y aristas perdidas en su redondeo.

![Soporte fresado](soporte_fresado.png)

## Soporte impreso (FDM) (no aplica)

No se puede producir cambiando solo los parámetros de la pieza: sus uniones no tienen un parámetro de altura que se pueda invertir.
