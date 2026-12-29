# Resumen del avance al 28-dic-2026

**Proyecto:** Prevención de la propagación de defectos en el modelado paramétrico mediante verificación
progresiva asistida por modelos de lenguaje en Fusion 360.

## En corto

Hay una primera versión del add-in que corre dentro de Fusion: revisa la pieza mientras se modela,
señala el problema, aconseja una corrección, la aplica con aprobación del diseñador y la puede revertir.
Un motor determinista decide; el modelo de lenguaje solo traduce umbrales y elige qué parámetro cambiar.

Lo que falta no es tanto programar como **demostrar**: casi toda la evidencia es con piezas propias.

## Cómo funciona

1. Tras cada comando, el extractor mide la pieza y el motor la evalúa. No usa el modelo.
2. Al pedir consejo, el motor mueve cada parámetro un 1 % para ver cuáles mejoran la medida.
3. Si hay más de un candidato, el modelo elige uno y da una explicación de una frase.
4. El motor calcula el valor y lo prueba sin modificar la pieza. Si no sirve, prueba el siguiente.
5. El diseñador decide si se aplica. Se verifica de nuevo y se puede revertir.

## Exploración de la API (noviembre y diciembre)

| Tema | Resultado |
|---|---|
| Errores que Fusion da por sanos | 16 documentados, con capturas los primeros 14 |
| Errores inyectados en tres piezas (torneado, fresado, FDM) | 18 de 18 detectados; Fusion no avisó en ninguno |
| Rastreo hasta el parámetro (mismos 18) | 16 por caras; 17 entre los dos primeros por sensibilidad |
| Corrección sugerida sin crear otro error | 17 de 18 |
| Piezas ajenas de NIST (11, sin historial) | Las reglas corren; no apareció ningún defecto real de diseño, casi todo es ruido o depende del taller |
| Límites de las reglas (24) | 6 por dato o norma, 11 por consenso, 5 parciales, 2 por reemplazar. No son un estándar formal |

## El add-in (24 y 25 de diciembre)

| Qué | Resultado |
|---|---|
| Ciclo completo en Fusion | 4 de 4 errores corregidos y revertidos, con la pieza idéntica |
| Tiempo de revisión, pieza de unas 20 caras | 23 a 79 ms |
| Piezas de 247, 405 y 493 caras | 0.46, 0.85 y 2.5 s; la última pasa a revisión manual |
| Umbrales escritos en frases | Funciona; en 26 frases reservadas, 24 exactas con el modelo y 11 sin él |
| Avisos pasajeros | Con redondeos al final, de 17 de 30 pasos con aviso a 0 de 30. Con órdenes al azar, de 157 a 2 de 294 |
| Pruebas automáticas | 39 de motor y extractor y 34 de sesión, todas pasan (28-dic) |

**Pendiente y violación:** lo que quizá solo falta terminar (esquina sin redondear, cuerpos sin unir)
sale en gris como pendiente. La «Revisión final» lo cuenta como violación.

### Modelos locales (67 frases)

| Modelo | Exactas | Equivocadas | Inventa algo | s por frase |
|---|---|---|---|---|
| Qwen3.5 4B | 63 | 3 | 1 | 0.98 |
| Nemotron 3 Nano 4B (el que usa el add-in) | 59 | 6 | 13 | 1.04 |
| Granite 4.2 3B | 54 | 5 | 8 | 0.68 |
| LFM3 1.7B | 45 | 12 | 17 | 0.42 |
| Sin modelo | 28 | 22 | - | 0 |

Para **elegir el parámetro**, en cambio, el Nemotron no supera a la regla simple (5 de 7 los dos).

## Límites conocidos

- **Callejón sin salida en ranuras angostas** (visto en la demostración del 28-dic): el radio no cabe,
  el consejo dice «Cambia el radio» y no que hay que ensanchar la ranura. Se decidió dejarlo así.
- Corrige un parámetro a la vez.
- Un solo eje de herramienta: que no haya violaciones no significa que la pieza esté bien.
- Con cuerpos sin unir revisa solo el primero. Sin historial no revisa.
- Falta una pieza ajena con historial de Fusion.
- Las frases de prueba las escribió Claude, no diseñadores.

## Frente al perfil

- **Hecho:** catálogo con umbrales y fuentes; validez topológica, radio interno y cavidades (más agujeros
  y alcance de herramienta); reporte con operación de origen; rastreo de parámetros de usuario; modelo
  para umbrales y correcciones; aprobación, verificación y reversión; verificación tras cada comando.
- **Falta:** revisar solo lo afectado por cada operación (hoy revisa toda la pieza).
- **Parcial:** piezas de prueba y evaluación (latencia, detección, robustez, comparación con Fusion).

## Lo que sigue

En el código: detector de cotas que no se cumplen (error 16), reglas validadas que aún no están
(altura/espesor de pared, agujero mínimo, roscas) y pasar espesor de pared y accesibilidad al add-in.

Recomendación del 25-dic, **todavía sin decidir**: dejar de agregar funciones, dedicar enero a probar con
piezas ajenas y redactar en febrero. Primer paso: pedir a cinco personas que usen Fusion una pieza propia
para fresar, con historial.

Decisiones abiertas: cambiar el modelo del add-in a Qwen3.5 4B, y confirmar si el tutor acepta la
justificación de los límites.

## Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Código del add-in y sus pendientes | [prototipo/README.md](prototipo/README.md) |
| Exploración de la API, con cifras | [README.md](README.md) |
| Fuentes y justificación de las reglas | [docs/validacion_reglas.md](docs/validacion_reglas.md), [docs/justificacion_reglas.md](docs/justificacion_reglas.md) |
| Capturas de los errores silenciosos | [capturas/silenciosos](capturas/silenciosos/README.md) |

El código está en la rama local `extractor-y-asesor`, 21 commits por delante de `origin/main`, **sin subir
a GitHub**.
