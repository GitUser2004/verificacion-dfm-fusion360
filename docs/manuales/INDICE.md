# Límites físicos en los documentos oficiales de Haas

Descargados de haascnc.com el 7 de diciembre de 2026. Las copias resaltadas están en esta carpeta;
no se versionan porque son documentos de Haas. La página es la que muestra el visor de PDF. Cada
resaltado lleva un comentario en español.

## Fresadora Haas VF-2

**Plano de máquina** (VF-2-2SS-2TR, 11/2021): `VF-2_plano_resaltado.pdf`

| Pág. | Límite | Valor |
|---|---|---|
| 4 | Recorrido del eje X | 762 mm |
| 4 | Recorrido del eje Y | 406 mm |
| 4 | Recorrido máximo del eje Z | 508 mm |
| 4 | Distancia de la nariz del husillo a la mesa | 102 a 610 mm |
| 6 | Ancho útil de la mesa | 368 mm |
| 6 | Giro máximo del cambiador de herramientas | 612 mm |

**Manual del operador de fresadora** (NGC, 2024): `Fresadora_manual_2024_resaltado.pdf`

| Pág. | Límite | Valor |
|---|---|---|
| 27 | Piezas sobredimensionadas o mal sujetas | No mecanizar |
| 165 | Separación entre herramientas, cambiador de 20 | 3.6 pulg (91 mm) |
| 168 | Herramienta "grande" en cono 40 | Más de 76 mm de diámetro |
| 168, 170 | Herramienta "pesada" en cono 40 | 4 lb (1.8 kg) o más |

## Torno Haas TL-1

**Plano de máquina** (11/2021): `TL-1_plano_resaltado.pdf`

| Pág. | Límite | Valor |
|---|---|---|
| 4 | Diámetro máximo de pieza | 406 mm |
| 4 | Con torreta de 4 estaciones, sin herramienta | 203 mm |
| 4 | Con portabarra de mandrinar instalado | 180 mm |
| 5 | Recorrido del eje X | 203 mm |
| 5 | Recorrido del eje Z | 762 mm |

**Suplemento del torno de taller** (2020): `TL-1_suplemento_resaltado.pdf`

| Pág. | Límite | Valor |
|---|---|---|
| 35 | Holgura entre el eje del contrapunto y la torreta de 4 | Más de 45 mm |
| 37 | Altura de herramienta en la torreta de 8 | 1/2 pulg (12.7 mm) |
| 37 | Torreta de 8 con contrapunto | No recomendada |
| 39 | Luneta | Apoyo para ejes largos o delgados |

**Manual del operador de torno** (2023): `Torno_manual_2023_resaltado.pdf`

| Pág. | Límite |
|---|---|
| 16 | No superar la velocidad nominal del plato |
| 16, 29 | La barra sin apoyo no debe salir del tubo de tracción |
| 16, 29 | Las mordazas no deben sobresalir del plato |
| 16 | No mecanizar piezas más grandes que el plato |

## Contraste con `perfiles/haas_referencia.json`

| Dato del perfil | Documento oficial | Resultado |
|---|---|---|
| Recorridos VF-2: 762, 406, 508 | Plano p. 4 | Coincide |
| Diámetro máximo en poste: 406 | Plano TL-1 p. 4 | Coincide |
| Diámetro máximo con torreta: 203 | Plano TL-1 p. 4 | Coincide sin herramienta; con portabarra de mandrinar es 180 |
| Largo máximo: 762 | Plano TL-1 p. 5 | 762 es el recorrido del eje Z, no el largo máximo de pieza |

## Lo que no está en los pasajes encontrados

- Límites de diseño de pieza: profundidad/ancho, radio interno, espesor de pared, largo/diámetro.
- Carga máxima de mesa, rpm máximas y diámetro y peso máximos de herramienta de cada modelo. La
  ficha web del modelo debería darlos; no se revisó.

La búsqueda fue por palabras clave en los manuales, no una lectura completa.

## Originales

- Plano VF-2: <https://haascnc.com/content/dam/haascnc/pdp_feed/mld/VF-2-2SS-2TR_MLD_11_2021.pdf>
- Plano TL-1: <https://haascnc.com/content/dam/haascnc/pdp_feed/mld/tl-1_mld_12_2021.pdf>
- Suplemento TL: <https://haascnc.com/content/dam/haascnc/en/service/manual/supplement/english---toolroom-lathe-operator's-manual-supplement--2020.pdf>
- Manual de fresadora: <https://haascnc.com/content/dam/haascnc/en/service/manual/operator/english---mill-ngc---operator's-manual---2024.pdf>
- Manual de torno: <https://haascnc.com/content/dam/haascnc/en/service/manual/operator/english_lathe_interactive_manual_print_version_2023.pdf>
