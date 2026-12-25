# Prototipo: primera versión del verificador

Desde esta carpeta, sin Fusion:

```bash
python test_prototipo.py      # 18 pruebas: motor, extractor y modelos
python test_sesion.py         # 15 pruebas: el ciclo completo con una pieza simulada
python demo_motor.py          # el motor sobre un contexto de ejemplo
python demo_agente.py         # el asesor sin modelo contra los 18 errores de la demo 08
python demo_agente.py ollama  # lo mismo con un modelo local (hay que instalar Ollama)
python demo_agente.py lmstudio:<modelo>@<puerto>  # con un modelo cargado en LM Studio (lms server start)
```

```
motor/
  nucleo.py    Regla, Hallazgo, Violacion, evaluar() y el selector por operación
  catalogo.py  topología, radio interno, cavidades y agujeros, con los límites de docs/validacion_reglas.md
extractor.py   lee la pieza abierta en Fusion y arma el contexto del motor
sesion.py      une todo: revisa, rastrea, pide consejo, verifica, aplica y revierte
VerificadorDFM/  el add-in de Fusion: eventos y panel, sin lógica propia
agente/
  modelos.py   Respaldo (sin modelo), Ollama, LM Studio, Haiku
  asesor.py    una llamada: el modelo elige entre los candidatos del motor
  segundo_plano.py  corre el asesor en un hilo y descarta los consejos viejos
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
3. **Aconsejar.** El motor mueve cada parámetro directo un 1 %, ve cuáles cambian la medida y los
   devuelve. El modelo elige uno en segundo plano. El motor calcula el valor, lo prueba y lo devuelve; si
   no resuelve o crea otra violación, prueba el siguiente candidato.
4. **Aplicar.** Solo con el clic del diseñador. Vuelve a medir y, si no se cumple lo previsto, lo deshace.
5. **Revertir.** Devuelve el valor y compara la huella de la pieza, porque en Fusion el mismo valor no
   garantiza la misma pieza (demo 09).

Los parámetros con fórmula (`d1 / 2`) no se tocan. Una esquina viva no tiene parámetro: se aconseja el
redondeo. En `VerificadorDFM/config.json` se eligen el perfil, el modelo (`respaldo`,
`lmstudio:<modelo>@<puerto>`, `ollama:<modelo>`, `haiku`) y el eje de herramienta. Si el modelo no
responde, el asesor usa el respaldo.

## El modelo local

Nemotron 3 Nano 4B (Q4_K_M, 2.84 GB, repositorio de NVIDIA) en LM Studio, sin razonamiento, en una
RTX 4050 de 6 GB: ocupa unos 3.3 GB de memoria de video. Medido el 24-dic-2026 con los errores guardados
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
- Tarda unos 3.3 s por consulta; con razonamiento, unos 7 s.

```bash
lms server start
lms load nvidia-nemotron-3-nano-4b --gpu max -c 4096
```

## Estado (24-dic-2026)

**Nada de esta carpeta se ha ejecutado dentro de Fusion todavía.** El extractor, la sesión y el arranque del
add-in se probaron con dobles; el rastreo por sensibilidad y la corrección son los de `demos/procesos.py`,
medidos en la demo 08.

Por comprobar en Fusion:

- las demos 17 (extractor) y 18 (ciclo completo y add-in), y el tiempo de revisión en piezas reales;
- que cambiar parámetros desde el evento propio funcione, y cuántos pasos de deshacer agrega;
- que `activeCommand` valga `SelectCommand` cuando no hay un comando en curso;
- el panel a 340 px dentro de Fusion.

Por hacer:

- más casos con dos o más candidatos, para saber si el modelo aporta algo sobre el respaldo;
- pasar los límites validados a `demos/procesos.py`. Según los datos guardados, 2 de los 18 casos de la
  demo 08 dejarían de ser violación: el agujero de relación 5 (sería aviso) y el eje de 230 mm (cabe en el
  torno del perfil). Hay que elegir otros valores y repetir la demo;
- que el modelo ayude a configurar los umbrales, como dice el perfil del proyecto;
- espesor de pared y accesibilidad (reglas deseables), que hoy solo están en las demos.
