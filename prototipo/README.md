# Prototipo: primera versión del verificador

## Versión 3 (rama `version-3`, 30-dic-2026)

La versión 2 con los 13 límites de fresado en el motor: 20 reglas contra 10. Probada con 47 y
44 pruebas y dentro de Fusion 2707.1.38 (demo 23), en piezas propias de medidas conocidas.

| Límite nuevo | Aviso | Violación | De dónde sale la medida |
|---|---|---|---|
| Profundidad / diámetro de fresa | 6 | - | La fresa más gruesa que cabe en la cavidad |
| Diámetro de agujero | 3 mm | 2.5 mm | Los agujeros que ya se medían |
| Espesor de pared | 0.8 mm | 0.5 mm | `separacion_minima`: solo la pared más delgada |
| Altura / espesor de pared | 8 | 15 | `paredes_verticales`: caras planas paralelas a la herramienta |
| Largo de rosca / diámetro | 2 | 1.5 | `roscas`: interiores, del componente raíz |
| Recorridos de la máquina | - | los del perfil | La caja que envuelve la pieza, en cualquier orientación recta |

- Si una medición nueva falla, se anota en «Sin medir» y el resto se revisa igual.
- Las paredes se buscan hasta 2 mm (`PARED_INTERES_MM`): sus umbrales no pueden pasar de ahí.
- Con la fresa del perfil (alcance 19.99 mm) la regla de profundidad / fresa no llega a verse: antes actúa el alcance.
- Los umbrales nuevos se ven en el panel con su fuente y se cambian desde el perfil, todavía no con frases.

| Qué se midió en Fusion | Resultado |
|---|---|
| Piezas de medidas conocidas (demo 23) | 21 de 21: mide lo que debe y saltan solo las reglas que deben |
| Aconsejar, aplicar y revertir las reglas nuevas (`corregir=true`) | 6 de 6, y la pieza vuelve a ser la misma |
| Avisos pasajeros en las 35 piezas sanas (demo 21) | Los mismos que antes: las reglas nuevas no agregan ninguno |
| Pared de 0.5 mm de la semilla (demo 21) | Avisa en la operación que la crea; antes el add-in no la veía |
| Ciclo completo y pendientes (demos 18 y 22) | 4 de 4, y 18 de 18 igual que antes |
| Extraer en piezas de NIST de 247, 405 y 493 caras | 0.71, 1.0 y 2.6 s (antes 0.46, 0.85 y 2.5). Buscar paredes cuesta de 0.3 a 0.7 s |

La primera corrida encontró dos errores que las pruebas con piezas simuladas no podían ver, los dos en las roscas: pedir
`inputCylindricalFaces` falla si no se retrocede el historial, y el largo de rosca de un taladro es de una operación que
no aparece en él. Además, `majorDiameter` de un M6 interior es 6.147 mm: se usa el diámetro nominal.

Límites encontrados:

- **La esbeltez se mide sobre el único eje de herramienta.** Una placa delgada modelada de pie sale como pared demasiado
  esbelta aunque se pueda fresar acostada (pasa en FTC-07 de NIST).
- La altura de una pared curva, como la de un tubo, no se mide; su espesor sí.
- Un hueco con rosca *modelada* ya no parece un cilindro entero y sale como radio y ranura muy cerrados.
- Se corrige una regla por vez: subir un agujero de 1.5 a 2.1 mm arregla su profundidad y deja su diámetro bajo el mínimo.

El torneado sigue fuera del add-in.

## Versión 2 (rama `version-2`, 28-dic-2026)

Mismo motor de reglas. Se escribió probándola solo sin Fusion; corrió por primera vez en Fusion el 30-dic-2026, con la
versión 3: ciclo completo, cotas de operación y el add-in con sus eventos. Las cifras de más abajo son de la versión 1.

- **Del defecto a la cota:** sigue cara, operación y cota, así que corrige también cotas de boceto y de operación,
  no solo parámetros de usuario. De una fórmula sube al parámetro del que depende.
- **El motor elige el parámetro;** el modelo solo desempata. Las explicaciones son del motor.
- **«Sugiero» o «lo ideal»** quedan como recomendación y no como límite.
- **Ranuras:** el consejo dice el ancho mínimo que pide el radio.
- **Registro:** cada revisión se anota en `VerificadorDFM/registro.jsonl`.
- **Modelo:** Qwen3.5 4B.

Falta: revisar solo lo que cambió (antes hay que medir dónde se va el tiempo).

Desde esta carpeta, sin Fusion:

```bash
python test_prototipo.py      # 47 pruebas: motor, extractor, umbrales, modelos y avisos pasajeros
python test_sesion.py         # 44 pruebas: el ciclo completo con una pieza simulada
python demo_motor.py          # el motor sobre un contexto de ejemplo
python demo_umbrales.py       # frases a umbrales, sin modelo (con modelo: ver el archivo)
python demo_agente.py         # el asesor sin modelo contra los 18 errores de la demo 08
python demo_agente.py ollama  # lo mismo con un modelo local (hay que instalar Ollama)
python demo_agente.py lmstudio:<modelo>@<puerto>  # con un modelo cargado en LM Studio (lms server start)
python demo_modelos.py        # la comparación de modelos ya medida (cómo medir otro: ver el archivo)
```

```
motor/
  nucleo.py    Regla, Hallazgo, Violacion, evaluar() y el selector por operación
  catalogo.py  topología, radio interno, cavidades y agujeros, con los límites de docs/validacion_reglas.md
  umbrales.py  qué umbrales se pueden cambiar, entre qué valores y con qué fuentes
extractor.py   lee la pieza abierta en Fusion y arma el contexto del motor
sesion.py      une todo: revisa, rastrea, pide consejo, verifica, aplica y revierte
pasajeros.py   sigue cada aviso de un paso al siguiente, para medir cuáles se van solos (demo 21)
VerificadorDFM/  el add-in de Fusion: eventos y panel, sin lógica propia
agente/
  modelos.py   Respaldo (sin modelo), Ollama, LM Studio, Haiku
  asesor.py    una llamada: el modelo elige entre los candidatos del motor
  configurador.py   convierte una frase del diseñador en cambios de umbrales
  segundo_plano.py  corre las consultas en un hilo y descarta las respuestas viejas
```

El motor es Python puro: recibe un contexto con las mediciones ya extraídas. Dentro de Fusion lo arma
el extractor, con ClaudeBridge en ejecución (desde la carpeta del proyecto):

```bash
python demos/puente.py 17_extractor.py              # dos piezas de prueba
python demos/puente.py 17_extractor.py actual=true  # el diseño abierto, sin modificarlo
```

## El add-in

En Fusion: Shift+S > Add-Ins > "+" > elegir la carpeta `prototipo/VerificadorDFM` > Run. Usa también
`demos/comun.py`, `demos/procesos.py` y `perfiles/`, así que hay que dejar el proyecto completo.

1. **Revisar.** Tras cada comando, si algún cuerpo cambió, mide y evalúa. Si tarda más de `pausa_ms`
   (1500), pasa solo a revisión manual.
2. **Señalar.** Selecciona las caras y centra la cámara.
3. **Aconsejar.** El motor mueve cada parámetro directo un 1 % y ve cuáles acercan la medida a su límite,
   sea porque mueven la medida (el radio) o el límite (el fondo que lo exige). El modelo elige uno en
   segundo plano. El motor calcula el valor y lo prueba; si no resuelve o crea otra violación, prueba el
   siguiente. Todo ocurre en un comando que se cancela: la pieza no cambia y no queda nada en Ctrl+Z.
4. **Aplicar.** Solo con el clic del diseñador. Vuelve a medir y, si no se cumple lo previsto, lo deshace.
   Es un solo paso de Ctrl+Z.
5. **Revertir.** Devuelve el valor y compara la huella de la pieza, porque en Fusion el mismo valor no
   garantiza la misma pieza (demo 09).
6. **Revisión final.** Mientras se modela, lo que quizá solo falta terminar sale como **pendiente**, en gris: una
   esquina sin redondear, cuerpos sin unir o el documento vacío. Este botón, para cuando la pieza está lista, lo
   cuenta como violación. Si después se cambia algo, vuelve a la revisión normal.
7. **Umbrales.** El panel muestra cada umbral con su fuente. El diseñador escribe su herramienta o su criterio
   («uso una fresa de 4 mm con 12 mm de alcance y agujeros de hasta 8 diámetros»), ve el cambio propuesto y su
   efecto en la pieza, y lo aprueba. Queda en `VerificadorDFM/ajustes.json`, por perfil, y se puede volver atrás.

Pendiente no es lo mismo que mal hecho. Siguen siendo violación, aunque se parezcan: la esquina viva que deja un
redondeo que no cupo o falló, la pieza que un corte partió en dos, la unión que no llegó a tocar y el sólido que está
dentro de otro componente, donde no se revisa. Se distinguen por la operación que hizo las caras o creó el cuerpo (demo 22).
Y una corrección nunca puede dejar una esquina viva, ni siquiera como pendiente.

Los parámetros con fórmula (`d1 / 2`) no se tocan. Una esquina viva no tiene parámetro: se aconseja el
redondeo. En `VerificadorDFM/config.json` se eligen el perfil, el modelo (`respaldo`,
`lmstudio:<modelo>@<puerto>`, `ollama:<modelo>`, `haiku`) y el eje de herramienta. Si el modelo no
responde, el asesor usa el respaldo.

## El modelo local

Nemotron 3 Nano 4B (Q4_K_M, 2.84 GB, repositorio de NVIDIA) en LM Studio, sin razonamiento, en una
RTX 4050 de 6 GB: ocupa unos 3 GB de memoria de video. El asesor pide un contexto de 4096; con el que LM Studio usa
solo (más de 70 000) llenaba la memoria que también necesita Fusion. Medido el 24-dic-2026 con los errores guardados
de la demo 08. Solo cuentan los 7 casos con dos o más candidatos; con uno solo no se consulta al modelo.

| | Aciertos de 7 | Con la lista al revés |
|---|---|---|
| Sin modelo (el que más mueve la medida) | 5 | 2 |
| Nemotron 3 Nano 4B | 5 | 6 |

- Elige sin dejarse llevar por el orden, pero con la lista ya ordenada por el motor **no supera al
  respaldo**. Son 7 casos: no alcanza para decir más.
- "Acierto" es elegir el parámetro que se cambió para romper la pieza. A veces hay otro igual de válido.
- Las explicaciones salían al revés en 4 de 14 respuestas ("aumentar la profundidad del agujero reduce la
  relación"). Desde que el motor le pasa la acción medida (aumentar o reducir) fueron 0 de 14. Además se
  descarta la que contradiga al motor o mencione medidas.
- Tarda de 1.0 a 1.3 s por consulta. Antes eran 3.3 s: dos se iban en resolver el nombre `localhost` en Windows, y ahora
  se usa la dirección 127.0.0.1.

```bash
lms server start   # el modelo se carga solo con la primera consulta (unos 6 s más) y se descarga a los 30 min
```

## Configurar umbrales con palabras

El modelo solo **traduce**: dice qué umbral es y copia el número como está escrito. Todo lo demás es del motor
(`agente/configurador.py`, `motor/umbrales.py`), sin modelo:

- convierte fracciones, porcentajes, coma decimal y pulgadas;
- descarta lo que no se apoye en el texto: ni el número ni el concepto pueden ser inventados;
- rechaza lo que está fuera de lo posible y avisa si se sale de lo que dan las fuentes;
- si no se dice el alcance de una fresa, lo estima en 3 × D (DIN 6527) y lo marca como estimado;
- avisa si algo se puede entender de dos formas.

Nada cambia hasta que el diseñador lo aprueba. Sin modelo hay una lectura simple por palabras clave.

### Qué tan bien funciona

Se compara el estado final de los umbrales con el esperado. «Equivocada» es proponer un cambio que no se pidió, lo
que el diseñador tendría que notar. «Sin protección» es la misma respuesta del modelo aceptada tal cual.

Hay un grupo de frases para ajustar y dos reservados, guardados en git antes de escribir la versión que medirían. Cada
uno midió una sola vez; el primero, ya medido, pasó a servir para ajustar la versión 2.

| Frases reservadas | Quién lee | Exactas | Incompletas | Equivocadas | Equivocadas sin protección |
|---|---|---|---|---|---|
| Primer grupo, 28 (versión 1) | Sin modelo | 18 | 3 | 7 | - |
| | Nemotron 3 Nano 4B | 22 | 3 | 3 | - |
| Segundo grupo, 26 (versión 2) | Sin modelo | 11 | 7 | 8 | 9 |
| | Nemotron 3 Nano 4B | **24** | 0 | **2** | 7 |

- **El modelo aporta aquí**, a diferencia de elegir el parámetro: entiende varias fresas, fracciones escritas con
  palabras y dos criterios en una frase.
- **Sin las validaciones del motor sería peligroso.** Inventa cosas en 6 de las 26 respuestas. Ante «sube todos los
  umbrales al doble» duplicó los números *de los ejemplos* y propuso cinco cambios; no pasó ninguno.
- Los dos errores que quedaron: tomó una recomendación («sugiero») como límite, y una pregunta como un pedido. Después
  de medir se agregó un aviso para esos dos casos.
- Tarda unos 1.3 s por frase con el modelo ya cargado. Con razonamiento se detuvo tras 10 frases: tardó hasta 37 s y en 6 no dio una respuesta
  válida.
- Son pocas frases y las escribió Claude, no diseñadores: falta probarlo con textos de otras personas.

Detalle frase por frase en `salidas/umbrales_nemotron.txt` y `salidas/umbrales_prueba_2.txt`.

### Con otros modelos (25-dic-2026)

Mismas instrucciones, esquema y validaciones: solo cambia el modelo. Con 26 frases limpias no se distinguían, así que
antes de probar ninguno se guardó en git un tercer grupo de 41, con trampas («el agujero mide 8 mm de diámetro y 30 de
fondo» no pide nada). Cuentan las 67 que nadie usó para ajustar. Todos en Q4_K_M, sin razonamiento, con temperatura 0 y
4096 de contexto.

| Modelo | Exactas de 67 | Equivocadas | Sin protección | Inventa algo | Elige bien, de 7 (y al revés) | s por frase | GPU |
|---|---|---|---|---|---|---|---|
| Qwen3.5 4B | **63** | **3** | 7 | **1** | 6 (5) | 0.98 | 3.1 GB |
| Nemotron 3 Nano 4B | 59 | 6 | 19 | 13 | 5 (6) | 1.04 | 3.1 GB |
| Granite 4.2 3B | 54 | 5 | 13 | 8 | 4 (3) | 0.68 | 2.5 GB |
| LFM3 1.7B | 45 | 12 | 28 | 17 | 5 (2) | 0.42 | 1.3 GB |
| Sin modelo | 28 | 22 | 25 | - | 5 (2) | 0 | 0 |

- **El diseño no depende de un modelo.** Los cuatro funcionan sin cambiar una línea y todos superan a la lectura sin
  modelo (el peor, 45 a 28: p = 0.0015, McNemar exacto).
- **Qwen3.5 4B es el mejor candidato.** La ventaja sobre el Nano en frases exactas puede ser suerte (p = 0.29), pero
  inventa mucho menos (1 frase contra 13, p = 0.0005) con la misma memoria y velocidad. Y el Nano jugaba con
  ventaja, porque las instrucciones se ajustaron con él. Para el diseñador el cambio se nota poco: el motor ya descarta
  lo inventado, y las equivocadas que le llegan sin un aviso de duda son 2 con cada uno.
- **LFM3 1.7B es 2.5 veces más rápido y usa menos de la mitad de memoria, pero no alcanza** (p = 0.004 frente al Nano):
  confunde agregar con reemplazar y ranura con agujero. Entre Granite y el Nano no hay diferencia clara (p = 0.18).
- **Las validaciones del motor hacen falta con todos**: sin ellas las equivocadas se duplican o más.
- **Hay errores que no arregla otro modelo.** «Quita la de 6 y deja solo una de 4» falla en los cuatro: el esquema admite
  una sola acción y todos eligen «quitar» en vez de «reemplazar». Las recomendaciones («sugiero», «lo ideal»,
  «preferiría») las fallan tres de los cuatro, casi siempre porque las toman como límite; Qwen falla una.
- Los 7 casos de elegir el parámetro siguen sin alcanzar para ordenar modelos.
- La configuración que recomienda cada fabricante no cambia el orden: Qwen 63, Granite 52 y LFM3 45 (con temperatura 0,
  la del add-in: 63, 54 y 45).

De dónde sale cada uno, con su SHA-256 comprobado contra Hugging Face:

| Archivo | Tamaño | Licencia |
|---|---|---|
| `lmstudio-community/Qwen3.5-4B-GGUF`, `Qwen3.5-4B-Q4_K_M.gguf` | 2.71 GB | Apache 2.0 |
| `nvidia/NVIDIA-Nemotron-3-Nano-4B-GGUF`, `NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf` | 2.84 GB | NVIDIA Nemotron Open Model License |
| `lmstudio-community/granite-4.2-3b-GGUF`, `granite-4.2-3b-Q4_K_M.gguf` | 2.24 GB | Apache 2.0 |
| `LiquidAI/LFM3-1.7B-GGUF`, `LFM3-1.7B-Q4_K_M.gguf` | 1.10 GB | LFM 1.0: uso comercial solo por debajo de 10 millones de dólares al año |

Detalle frase por frase en `salidas/modelos/`.

## Estado (24-dic-2026)

**Corre dentro de Fusion** (2707.1.38), en documentos nuevos sin guardar: el extractor, el ciclo completo y
el add-in con su panel, sus eventos y el Nemotron. Lo que se midió:

| Qué | Resultado |
|---|---|
| Cavidad de 25 mm con radios de 4 mm (demo 17) | Las 4 esquinas y el alcance de la fresa; nada en la pieza sana |
| Cuatro parámetros rotos en el soporte (demo 18) | 4 de 4 detectados y corregidos; al revertir, la misma huella en los 4 |
| Umbrales con una frase, en el add-in | Traducida, con su efecto, aceptada, recordada al reiniciar y devuelta al perfil |
| Ctrl+Z después de aconsejar y aplicar, en el add-in | El primero quita la corrección; el segundo ya es el último cambio del diseñador |
| Probar valores en el eje de la demo 09 (demo 19) | La pieza vuelve idéntica; cambiando y devolviendo el parámetro, no |
| Revisar una pieza de unas 20 caras, con la operación de origen | 23 a 79 ms |
| Saber si algo cambió, tras cada comando | 0.2 ms |
| Aconsejar y calcular el valor con 8 parámetros, sin el modelo | 0.9 a 1.1 s |
| Extraer en piezas de NIST de 247, 405 y 493 caras | 0.46, 0.85 y 2.5 s |

La de 493 caras supera `pausa_ms`: pasaría a revisión manual. La demo 18 usa el soporte de la demo 08, que
es una pieza propia. Falta una pieza ajena con historial.

```bash
python demos/puente.py 17_extractor.py nist=3       # tiempos en las piezas de NIST más grandes
python demos/puente.py 18_verificador.py            # el ciclo completo
python demos/puente.py 18_verificador.py paso=abrir # una pieza de prueba con el add-in en marcha
```

Limitaciones encontradas:

- **Una esquina olvidada se da por error recién en la revisión final.** Hasta entonces está a la vista como pendiente,
  porque no hay cómo saber si se olvidó o si falta: ver [Avisos pasajeros](../README.md#avisos-pasajeros).
- **Con cuerpos sin unir revisa solo el primero**, y lo dice.
- **La copia reflejada de un saliente que cae fuera de la pieza** sale como cuerpo sin unir, y es un error: Fusion no dice
  qué copió una simetría sin mover el marcador. La revisión final sí la cuenta como violación (demo 22).
- **Sin historial (modelado directo) no revisa**: el panel muestra el error.
- **Un solo eje de herramienta.** Lo que no entra por ese eje no se mide, así que "ninguna regla violada" no
  significa que la pieza esté bien. En una de NIST (493 caras) no salió nada por ese motivo o por otro sin
  revisar.
- El aspecto del panel se revisó en un navegador, no en la ventana de Fusion.

Frente al perfil del proyecto:

| Compromiso | Estado |
|---|---|
| Catálogo con umbrales configurables y sus fuentes | Hecho: `motor/umbrales.py` y el panel |
| Validez topológica, radio interno y aspecto de cavidades | Hecho, más agujeros y alcance de herramienta |
| Reportar regla, entidades, valor medido, umbral y operación de origen | Hecho |
| Rastrear hasta el parámetro de origen | Hecho para parámetros de usuario con valor directo |
| Modelo de lenguaje para configurar umbrales y proponer correcciones | Hecho |
| Aprobación del diseñador, verificación y reversión | Hecho |
| Verificar tras cada operación, sin bloquear | Hecho tras cada comando; con más de 1.5 s pasa a manual |
| Revisar solo las entidades afectadas, según el tipo de operación | **Falta**: se revisa la pieza completa. El motor ya sabe elegir reglas por operación, pero la sesión no lo usa |
| Piezas de prueba con defectos conocidos | Parcial: el soporte, que es propio. Falta una pieza ajena con historial |
| Latencia, detección por regla, robustez y momento de detección frente a Fusion | Parcial: latencia, detección y avisos pasajeros |

Por hacer:

- las cotas que no se cumplen (error 16 del README principal), que ya tienen detector;
- más casos con dos o más candidatos, para saber si el modelo aporta algo al elegir el parámetro;
- que el motor trate como recomendación lo que se escribe con «sugiero», «lo ideal» o «preferiría»: hoy solo avisa de
  la duda, y es el error más repetido entre los modelos;
- las reglas de torneado, y la salida de rosca y la profundidad de ranura, que no tienen medida
  (ver `docs/validacion_reglas.md`, sección 8);
- accesibilidad (regla deseable), que hoy solo está en las demos.
