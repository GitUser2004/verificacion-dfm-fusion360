# Prototipo: primera versión del verificador

Desde esta carpeta, sin Fusion:

```bash
python test_prototipo.py      # 16 pruebas: motor, extractor y modelos
python test_sesion.py         # 15 pruebas: el ciclo completo con una pieza simulada
python demo_motor.py          # el motor sobre un contexto de ejemplo
python demo_agente.py         # el asesor sin modelo contra los 18 errores de la demo 08
python demo_agente.py ollama  # lo mismo con un modelo local (hay que instalar Ollama)
python demo_agente.py lmstudio:<modelo>  # con un modelo cargado en LM Studio (lms server start)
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
`lmstudio:<modelo>`, `ollama:<modelo>`, `haiku`) y el eje de herramienta.

## Estado (24-dic-2026)

**Nada de esta carpeta se ha ejecutado dentro de Fusion.** El extractor, la sesión y el arranque del
add-in se probaron con dobles; el rastreo por sensibilidad y la corrección son los de `demos/procesos.py`,
medidos en la demo 08.

Por comprobar en Fusion:

- la demo 17 y el tiempo de revisión en piezas reales;
- que cambiar parámetros desde el evento propio funcione, y cuántos pasos de deshacer agrega;
- que `activeCommand` valga `SelectCommand` cuando no hay un comando en curso;
- el panel a 340 px dentro de Fusion.

Por hacer:

- probar un modelo local; el respaldo sin modelo acierta 15 de 18, y 5 de 7 cuando hay que elegir;
- pasar los límites validados a `demos/procesos.py`. Según los datos guardados, 2 de los 18 casos de la
  demo 08 dejarían de ser violación: el agujero de relación 5 (sería aviso) y el eje de 230 mm (cabe en el
  torno del perfil). Hay que elegir otros valores y repetir la demo;
- que el modelo ayude a configurar los umbrales, como dice el perfil del proyecto;
- espesor de pared y accesibilidad (reglas deseables), que hoy solo están en las demos.
