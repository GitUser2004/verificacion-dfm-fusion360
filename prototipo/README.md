# Prototipo: motor de reglas y asesor

Desde esta carpeta, sin Fusion:

```bash
python test_prototipo.py      # 16 pruebas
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

**Estado (24-dic-2026).** El extractor solo se probó con un doble de la pieza: falta correr la demo 17
en Fusion. Ningún modelo de lenguaje se probó todavía. Falta el add-in que una el extractor, el motor
y el asesor con el panel. Los límites validados están en `motor/catalogo.py`; `demos/procesos.py` sigue
con los anteriores, porque cambiarlo obliga a repetir en Fusion las demos cuyas cifras cita el README.
