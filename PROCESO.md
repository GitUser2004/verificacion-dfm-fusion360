# Cómo fue el proceso (24 al 28 de diciembre de 2026)

Registro de esta sesión de trabajo con Claude Code: la planeación, las técnicas, los errores y lo que falta.
Los resultados en cifras están en [RESUMEN.md](RESUMEN.md). Sirve como punto de comparación para probar otras versiones.

## 1. Punto de partida

Ya existía la exploración de la API de Fusion (noviembre y diciembre): demos, catálogo de errores
silenciosos y validación de los límites con fuentes. No había complemento. Lo del 21 y 22 de diciembre se
guardó como primer commit (`2fab86e`) antes de empezar.

## 2. Planeación

### Reglas acordadas al inicio

| Tema | Acuerdo |
|---|---|
| Qué se podía cambiar | Extractor y sus pruebas, límites validados, asesor en segundo plano y add-in |
| Fusion | Solo documentos nuevos, sin guardar; no tocar tus diseños ni la nube |
| Git | Commits locales en una rama nueva, uno por avance; nada a GitHub |
| Modelos | Locales y pequeños; preguntar antes de cada descarga |

La restricción que marcó el diseño: una RTX 4050 de 6 GB, compartida con Fusion.

### Principio de diseño

**El motor decide y el modelo de lenguaje asiste.** El motor es Python puro y determinista. El modelo nunca
toca Fusion: traduce frases a umbrales o elige entre candidatos ya medidos.

### Ciclo de trabajo

1. Escribir la prueba y verla fallar.
2. Hacer el cambio mínimo y correr las pruebas sin Fusion (con una pieza simulada).
3. Comprobarlo dentro de Fusion.
4. Medir y repetir las demos que comparten código, para ver que nada cambie.
5. Anotar en los README y hacer commit.

No fue un plan único escrito al principio: cada fase salió del resultado de la anterior y de tus pedidos.

## 3. Cronología

| Fase | Qué se hizo | Commit |
|---|---|---|
| Prototipo | Motor de reglas y pruebas de interfaz | `2fab86e` |
| Extractor | Lee la pieza de Fusion; asesor en segundo plano | `ca15372` |
| Add-in | Revisar, aconsejar, aplicar y revertir (solo simulado) | `230ebc9` |
| Modelo local | Nemotron 3 Nano 4B; la dirección la mide el motor | `ca7ed56` |
| Primera corrida real | Ciclo completo dentro de Fusion | `2e9bf4a` |
| Ctrl+Z limpio | Probar valores en un comando que se cancela | `28b0363` |
| Límites validados | Aviso y violación; demos repetidas | `9c7bb76`, `34993fd` |
| Umbrales con palabras | Frases de prueba escritas antes que el código | `2306c24` a `73ad655` |
| Comparación de modelos | Cuatro modelos locales, 67 frases | `1187713`, `ffcbbf2` |
| Primer consejo | Veredicto: falta evidencia, no código | (sin commit) |
| Avisos pasajeros | Medir los avisos que se van solos | `f6c88a0`, `e7945f2`, `7194d92` |
| Grupo cerrado | Error encontrado al preparar la medición | `2743690` |
| Pendientes | Separar «falta terminar» de «está mal» | `54d0a48`, `9e43826` |
| Demostración (28-dic) | El agente operando en Fusion, sin cambiar código | (sin commit) |
| Resumen y segundo consejo (28-dic) | Revisión del avance contra el perfil | (sin commit) |

## 4. Técnicas empleadas

### Con la API de Fusion
- **Cara → operación:** se invierte `Feature.faces`, porque la API no da el camino directo.
- **Operación → parámetro:** `createdBy` y `role` del parámetro.
- **Sensibilidad:** mover cada parámetro un 1 % y ver cuál acerca la medida a su límite.
- **Probar sin ensuciar:** los valores se prueban dentro de un comando que se cancela. La pieza vuelve
  idéntica y no queda nada en Ctrl+Z.
- **Huella de la pieza** (cuerpos, caras, volumen, área) para comprobar que revertir restauró de verdad.
- **Cuándo revisar:** al terminar un comando, solo si algún cuerpo cambió. Si tarda más de 1.5 s, pasa a manual.
- **Pendiente o violación:** se distingue por la operación que hizo las caras o creó el cuerpo.

### Con el modelo de lenguaje
- Respuesta con formato fijo (JSON), temperatura 0, sin razonamiento y contexto de 4096.
- Elección cerrada: solo entre candidatos del motor, con la acción ya medida (aumentar o reducir).
- Validación de la respuesta: se descarta lo inventado, lo que contradice al motor o menciona medidas.
- Respaldo sin modelo si no responde; consulta en un hilo aparte que descarta respuestas viejas.
- El modelo se descarga solo tras 30 minutos sin uso.

### Para medir
- Frases de prueba guardadas en git **antes** de escribir la versión que iban a medir.
- Lista de candidatos al revés, para ver si el modelo elige por el orden.
- Prueba estadística (McNemar exacto) para separar diferencias reales de suerte.
- Piezas que terminan sanas, armadas de 35 maneras, para contar avisos pasajeros.
- Romper el código a propósito en una copia, para ver que las pruebas lo detecten.
- Suma SHA-256 de cada modelo descargado.

### De trabajo
- **ClaudeBridge** para ejecutar las demos dentro de Fusion desde fuera.
- El panel se revisó en un navegador a 340 px antes de verlo en Fusion.
- **Consejo de modelos:** cinco posturas independientes, cinco revisiones anónimas y una síntesis.

## 5. Errores y tropiezos

### Del programa, encontrados y corregidos

| Error | Cómo apareció |
|---|---|
| El panel mostraba un consejo viejo si la pieza no volvía a ser la misma | Pruebas |
| La ubicación de las cavidades dependía del orden de las caras | Corrida en Fusion |
| Una advertencia previa de Fusion bloqueaba toda corrección | Corrida en Fusion |
| El modelo explicaba la corrección al revés en 4 de 14 respuestas | Evaluación del modelo |
| Un umbral en 0 hacía caer el programa | Pruebas |
| «Agrega un redondeo» en una esquina que ya tenía uno que no cabía | Demo 20 |
| Un grupo cerrado del historial ocultaba operaciones sin avisar | Al preparar la medición |
| El modelo cargado con el contexto por defecto llenaba la memoria de video | Medición de memoria |
| Cada consulta perdía 2 s resolviendo `localhost` | Medición de tiempos |
| Faltaba en el motor el radio recomendado respecto a la fresa | Revisión de las demos |

### Del proceso
- **Permisos por control remoto:** las tarjetas de acceso a la pantalla salen en la PC y se cerraban sin
  respuesta. Se resolvió pidiendo el permiso por chat.
- **Arranque de ClaudeBridge:** cambiar el manifiesto no bastó; Fusion guarda ese ajuste en otro sitio.
- **Afirmación sin comprobar:** se dijo que la suma del modelo coincidía antes de que la comprobación
  corriera. Se corrigió y se verificó.
- **Cifra mal interpretada:** «4 de 24 avisos se van solos» estaba mal, porque esas esquinas seguían
  violando. La demo 21 dio la medición correcta.
- **Prueba desactualizada** tras cambiar el límite de radio a 1/6.
- **Modelo con razonamiento:** tardaba hasta 37 s por frase y se abandonó.
- **Clics en el panel:** no los acepta sin tomar la pantalla; la demostración usó el mismo evento interno.
- **El primer resumen omitió límites** (ver la sección siguiente).

## 6. Lo que falta o falla

### Límites del complemento
- **Solo corrige parámetros de usuario** de valor directo. En una pieza ajena cotada directo en el boceto es
  probable que no proponga nada. **Sin probar.**
- **Ranura angosta:** aconseja cambiar el radio y no dice que hay que ensanchar. Se decidió dejarlo.
- Corrige un parámetro a la vez y usa un solo eje de herramienta.
- Revisa toda la pieza, no solo lo afectado, que es lo que dice el objetivo general.
- No están en el add-in: espesor de pared, accesibilidad, altura/espesor, agujero mínimo, roscas ni las
  cotas que no se cumplen.

### Evidencia y documento
- **No se mide la propagación**, que está en el título: cuánto cuesta corregir tarde frente a corregir al
  introducir el defecto.
- No hay piezas ajenas con historial ni usuarios externos.
- Los «18 de 18» son de scripts de demostración, no del add-in.
- Las frases de prueba las escribió Claude.
- Ningún fresador ni simulación CAM confirmó que lo señalado sea infabricable.
- Falta la matriz de trazabilidad comprometida en el perfil.
- RESUMEN.md no recoge que, en la demo 06, 24 de 24 violaciones aparecen en el paso que las origina.

### Decisiones abiertas
- Probar una pieza sin parámetros de usuario.
- Cambiar el modelo del add-in a Qwen3.5 4B.
- Subir la rama a GitHub: hoy el código está en un solo disco.
- Saber si el tutor acepta la justificación de los límites y la revisión de toda la pieza.
- Anotar la fecha de defensa, para priorizar.

## 7. Para probar otras versiones

Cada commit de la cronología es un punto de partida. Por ejemplo, para partir de antes de los pendientes:

```powershell
git switch -c version-sin-pendientes 7194d92
```

El estado actual es `9e43826`, en la rama `extractor-y-asesor`. Para comparar versiones con la misma vara:

| Medida | Cómo | Valor actual |
|---|---|---|
| Pruebas | `python prototipo/test_prototipo.py` y `python prototipo/test_sesion.py` | 39 y 34 pasan |
| Ciclo en Fusion | `python demos/puente.py 18_verificador.py` | 4 de 4 corregidos |
| Avisos pasajeros | `python demos/puente.py 21_avisos_pasajeros.py` | 2 de 294 pasos al azar |
| Pendiente o error | `python demos/puente.py 22_pendiente_o_error.py` | 18 de 18 |
| Umbrales con frases | `prototipo/demo_modelos.py` (ver el archivo) | 59 de 67 con Nemotron |

Las demos dentro de Fusion necesitan ClaudeBridge en marcha y escriben en `salidas/`: añade `salida=<nombre>`
para no pisar los resultados de otra versión. Un commit antiguo puede no tener todas las demos ni esa opción.

`RESUMEN.md` y `PROCESO.md` aún no están en ningún commit.
