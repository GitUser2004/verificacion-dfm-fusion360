# 14. El parámetro vuelve a su valor y la pieza no

## Bloque de prueba (demo 11) (silencioso)

Vista en corte por el eje. Mismo valor del parámetro: el boceto resolvió al otro lado del eje y la ranura de salida quedó enterrada como un anillo hueco (rojo). El boceto sigue "totalmente restringido".

![Bloque de prueba (demo 11)](bloque.png)

## Eje torneado (silencioso)

Vista en corte. Tras pasar por 15 mm y volver a 1.5 mm, la ranura de salida queda enterrada como un anillo hueco.

![Eje torneado](eje_torneado.png)

## Soporte fresado (avisa)

La caja pasa por 60 mm (su cota de posición vale 0) y al volver a 30 mm el boceto resuelve la solución espejo: la caja queda en el borde de la placa, medio fuera. Fusion avisa solo de dos aristas perdidas en el redondeo, no de que la caja cambió de sitio.

![Soporte fresado](soporte_fresado.png)

## Soporte impreso (FDM) (no aplica)

No se puede producir cambiando solo los parámetros de la pieza: ninguna cota de posición depende de un parámetro que pueda pasar por cero.
