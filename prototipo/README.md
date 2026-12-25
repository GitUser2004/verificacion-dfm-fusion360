# Prototipo: motor de reglas y asesor

Desde esta carpeta, sin Fusion:

```bash
python test_prototipo.py      # 9 pruebas
python demo_motor.py          # el motor sobre un contexto de ejemplo
python demo_agente.py         # el asesor sin modelo contra los 18 errores de la demo 08
python demo_agente.py ollama  # lo mismo con un modelo local (hay que instalar Ollama)
```

```
motor/
  nucleo.py    Regla, Hallazgo, Violacion, evaluar() y el selector por operación
  catalogo.py  topología, radio interno y relación de cavidad
agente/
  modelos.py   Respaldo (sin modelo), Ollama, Haiku
  asesor.py    una llamada: el modelo elige entre los candidatos del motor
```

El motor es Python puro: recibe un contexto con las mediciones ya extraídas. Falta el
extractor que arme ese contexto desde Fusion (se puede construir sobre `demos/comun.py`) y la
parte que corre el asesor en un hilo de fondo.
