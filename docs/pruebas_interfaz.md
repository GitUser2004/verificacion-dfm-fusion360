# Pruebas de la interfaz de Fusion por API

21-dic-2026, Fusion 2707.1.23, pieza semilla de la demo 01 (documentos sin guardar).

## Señalar en la vista (demo 15)

| Técnica | Aplicar | ¿Se ve dentro de una cavidad? | ¿Agrega paso de deshacer? |
|---|---|---|---|
| Selección (`activeSelections`) | 3 a 14 ms | Sí, se ve a través del cuerpo | No |
| Cámara | 2 a 3 ms | No aplica | No |
| Copia gráfica de la cara | 6 a 9 ms | Solo por la abertura | No (desaparece al deshacer otra cosa) |
| Etiqueta de texto | 5 a 15 ms | Solo fuera del material | No (igual) |
| Apariencia en la cara | 10 a 21 ms | Apenas | Sí |
| Opacidad del cuerpo | 1 ms | Sí, con el cuerpo transparente | Sí |

- La selección se pierde al cambiar opacidad, apariencia o un parámetro. Sobrevive a mover la cámara,
  a añadir gráficos y entre una ejecución y otra: conviene seleccionar al final.
- Gráficos, apariencia y opacidad sobreviven a un recálculo. `entityToken` reencuentra las caras.
- `depthPriority` no hizo visible una etiqueta enterrada en el material.
- Una cara pintada por API se lee como `FaceAppearanceSource`, no `Override`. `vistas.py` usa
  `Override` al quitar el rojo anterior, así que no lo quita (sin corregir).
- El deshacer se probó lanzando `UndoCommand` por API, no con Ctrl+Z.

## Probar valores sin dejar rastro (demo 19)

24-dic-2026, Fusion 2707.1.38. Para aconsejar una corrección hay que mover parámetros, medir y devolverlos.
Se comparó hacerlo directamente desde un evento con hacerlo en la vista previa (`executePreview`) de un
comando que después se cancela. Registro completo en `salidas/19_deshacer.txt`.

| Pieza y valores probados | Método | ¿Vuelve la pieza? | Ctrl+Z hasta el último cambio del diseñador |
|---|---|---|---|
| Soporte, `r_caja` = 4.04 y 3 mm | Directo | Sí | 4 |
| Soporte, `r_caja` = 4.04 y 3 mm | Vista previa cancelada | Sí | 1 |
| Eje, `ranura_prof` = 1.515 y 15 mm | Directo | **No**: 19 caras en vez de 17 | 4 |
| Eje, `ranura_prof` = 1.515 y 15 mm | Vista previa cancelada | Sí, idéntica | 1 |

- Dentro de la vista previa el modelo se recalcula en el momento: se puede medir con cada valor.
- La transacción se descarta al cancelar. En `destroy` la pieza ya es la original, incluso en el caso de la
  demo 09, donde devolver el valor no devuelve la pieza.
- Las caras conservan `tempId` y `entityToken` después de descartar.
- Deshacer (`UndoCommand`) sí recupera la pieza de la demo 09.
- Receta: `isAutoExecute = False`, `isExecutedWhenPreEmpted = False`, `doExecutePreview()` desde `activate`, y
  `terminateActiveCommand()` desde un evento propio, porque un comando no puede cancelarse desde los suyos.
- No se probó `executeFailed`, la otra vía de la API: puede abrir una ventana de aviso.

## Panel propio (add-in `SondaInterfaz`, demo 16)

- El panel queda acoplado a la derecha, dentro del lienzo (320 x 522), y carga en 0.25 s.
- Calcular 25 errores: 99 ms. `sendInfoToHTML` devuelve vacío; la respuesta llega como evento `response`.
- Clic simulado en un error: con transición suave de cámara (`isSmoothTransition = True`) 565 a 579 ms
  de ida y vuelta; sin ella, 7 a 10 ms. Cada movimiento suave bloquea unos 560 ms; el add-in ya no la usa.
- Los botones quedan en Utilities > Add-Ins.

## Diálogo de comando nativo

- `execute()` es diferido: el diálogo se abre al terminar el código que lo pide.
- Toma como entrada la cara que ya estaba seleccionada.
- Con el diálogo abierto se puede ejecutar código y pulsar en el panel sin que se cierre.
- Abrir otro comando lo cierra (`PreEmptedTerminationReason`): no sirve como lista permanente.

## Progreso y avisos

| Qué | Resultado |
|---|---|
| Panel durante un cálculo de 20 s con `adsk.doEvents()` | Se repinta en vivo |
| Lo mismo sin `doEvents` | El JavaScript recibe cada mensaje a 0.5 s, pero no se pudo ver el panel en pantalla |
| `ui.progressBar` | Ventana propia abajo a la derecha; `%v de %m` funciona |
| `ui.statusMessage` | Texto abajo a la derecha; la barra de progreso lo tapa |
| `ui.messageBox` | Bloquea: estuvo 236 s abierto y otro trabajo en cola no corrió hasta cerrarlo |

En la lista de métodos de `UserInterface` no hay notificaciones emergentes no bloqueantes.

## Pendiente

- Eventos al modelar a mano (SondaEventos, ya grabando en `salidas/eventos.jsonl`): editar una operación
  anterior, Ctrl+Z, cambiar un parámetro desde el diálogo y arrastrar el marcador.
