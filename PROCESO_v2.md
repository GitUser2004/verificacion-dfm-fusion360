# Proceso, segunda versión: todo lo que viene después del motor de reglas

Propuesta del 28-dic-2026. **Nada de esto está hecho ni medido.** Las cifras que aparecen son de la primera
versión, descrita en [PROCESO.md](PROCESO.md), y sirven de vara para comparar.

## 1. Qué se conserva y qué se rehace

Se conserva el motor de reglas (`prototipo/motor/`): recibe un diccionario con mediciones y devuelve
violaciones. Ese es el contrato. Todo lo demás puede cambiar mientras entregue ese diccionario.

| Etapa | Primera versión | Segunda versión |
|---|---|---|
| Orden de trabajo | Primero el código, la evidencia al final | Primero la evidencia, el código después |
| Piezas | Propias, con defectos puestos a propósito | Ajenas, con historial |
| Extracción | Toda la pieza tras cada comando | Solo lo que cambió |
| Origen del defecto | Mover cada parámetro de usuario un 1 % | Seguir la cadena cara, operación, cota |
| Qué se puede corregir | Parámetros de usuario | También cotas de boceto y de operación |
| Modelo de lenguaje | Traduce umbrales y elige el parámetro | Traduce umbrales y decide solo los empates |
| Evaluación | Detección, latencia, avisos pasajeros | Además, cuánto cuesta corregir tarde |

**Principio:** el motor decide y el modelo asiste, igual que antes.

## 2. Fase A: reunir la vara antes de programar

1. Pedir a cinco personas que usen Fusion una pieza propia para fresar, con historial.
2. Si no alcanzan, completar con Fusion 360 Gallery (Autodesk AI Lab): boceto y extrusión, licencia no comercial.
3. Separar las piezas en dos grupos: unas para desarrollar y otras que no se abren hasta la medición final.
4. Que otra persona, sin conocer las reglas, marque qué no podría fresar en cada pieza. Es la referencia.
5. Guardar en git las piezas permitidas, las marcas y las frases de prueba escritas por esas personas.
6. Pasar la primera versión por las piezas de desarrollo y anotar dónde falla.

**Sale de aquí:** una tabla de fallos reales. Ordena las fases siguientes: si un cambio no arregla nada de esa
tabla, se deja para el final.

## 3. Fase B: extracción por cambios

1. Medir dónde se va el tiempo en las piezas de 247, 405 y 493 caras (hoy 0.46, 0.85 y 2.5 s).
2. Guardar una huella por cara (tipo, área, caja envolvente) y la medición que salió de ella.
3. Tras cada comando, volver a medir solo las caras nuevas o distintas, y las cavidades que las usan.
4. La topología se revisa siempre completa, porque bloquea a las demás reglas.
5. Usar el selector por operación del motor (`aplicables`), que ya existe y la sesión no usa.

**Control:** en cada paso, el resultado por cambios debe ser igual al de revisar todo. Una sola diferencia es un
error.

**Por comprobar:** si las caras se pueden reconocer después de un recálculo. Si no, se guarda por operación.

**Meta:** ningún paso tarda más de 1.5 s en la pieza de 493 caras.

## 4. Fase C: del defecto a la cota

1. De la cara defectuosa, hallar la operación que la creó (esa inversión ya existe).
2. De la operación, tomar sus cotas y las del boceto que usa.
3. Si una cota es una fórmula (`d1 / 2`), subir hasta el parámetro del que depende y proponer ese.
4. Mover un 1 % solo esas cotas. La sensibilidad confirma, ya no busca a ciegas.
5. Probar el valor en el comando que se cancela, como antes.

**Por comprobar:** qué dependencias entre parámetros entrega la API.

**Riesgo:** una cota sin nombre (`d14`) no dice nada al diseñador. El panel debe nombrarla por su operación y su
boceto.

**Sin cambios:** no se agregan operaciones. Ante una esquina viva se aconseja el redondeo y, ante una ranura
angosta, el motor dice el ancho mínimo que hace falta (hoy solo dice «Cambia el radio»).

## 5. Fase D: el modelo de lenguaje, donde aporta

Lo medido dice que el modelo sirve para traducir umbrales y no supera a la regla simple al elegir el parámetro
(5 de 7 los dos).

1. Cambiar a Qwen3.5 4B (63 de 67 frases exactas, contra 59 de Nemotron).
2. El motor elige el parámetro. El modelo se consulta solo si dos candidatos quedan empatados, y recibe los
   nombres de las operaciones y los comentarios de los parámetros.
3. Las explicaciones salen de plantillas del motor, sin modelo.
4. Las recomendaciones («sugiero», «lo ideal») dejan de tomarse como límite.
5. Medir los empates con 30 casos o más. Si el modelo no supera a la regla, se reporta así y se quita.

## 6. Fase E: el add-in

1. Se mantiene la selección para señalar: es la única técnica probada que se ve dentro de una cavidad.
2. Se mantienen aprobar, verificar, revertir y la separación entre pendiente y violación.
3. Se agrega un registro local de cada aviso: en qué paso apareció, si se atendió y cuándo se fue. Es el dato que
   alimenta la fase F.

## 7. Fase F: medir la propagación

Es lo que promete el título y la primera versión no mide.

1. Reproducir el historial de cada pieza ajena paso a paso.
2. Anotar en qué paso aparece cada defecto y cuántas operaciones posteriores dependen de él.
3. Corregirlo en ese paso y corregirlo al final. Comparar: operaciones que fallan o cambian, avisos de Fusion y
   si la huella final es la esperada.
4. Contrastar la detección con las marcas de la otra persona y con una simulación de mecanizado en Fusion.
5. Comparar con los avisos propios de Fusion y con las dos versiones del verificador.

## 8. Ciclo de trabajo

1. Elegir un fallo de la tabla de la fase A.
2. Escribir la prueba y verla fallar.
3. Hacer el cambio mínimo y correr las pruebas sin Fusion.
4. Comprobarlo en Fusion con las piezas de desarrollo.
5. Anotar la cifra en una tabla de resultados y hacer commit.

Las piezas reservadas se abren una sola vez, al final.

## 9. Riesgos

| Riesgo | Qué hacer |
|---|---|
| Nadie entrega piezas a tiempo | Usar la galería de Autodesk y decirlo como límite |
| Reconocer caras entre recálculos no funciona | Guardar por operación; si tampoco, dejar la revisión completa y reportar tiempos |
| Las cotas de piezas ajenas están sin parametrizar o sin historial | Aconsejar sin corregir y contar cuántas son |
| El perfil limita las correcciones a parámetros de control directo | Confirmar con el tutor que una cota de boceto cuenta como tal |
| No alcanza el tiempo | La fase F vale más que las fases B a D |

## 10. Orden y recortes

A, F (con la primera versión), C, B, D y E. Así hay resultados sobre propagación aunque lo demás no se termine.

## 11. Vara de comparación

| Medida | Primera versión | Segunda versión |
|---|---|---|
| Pruebas automáticas | 39 y 34 pasan | |
| Ciclo completo en Fusion | 4 de 4 | |
| Revisión de la pieza de 493 caras | 2.5 s | |
| Piezas ajenas con al menos una corrección propuesta | Sin medir | |
| Defectos de la referencia detectados | Sin medir | |
| Avisos pasajeros, pasos al azar | 2 de 294 | |
| Frases de umbrales exactas | 59 de 67 | |
| Costo de corregir tarde frente a temprano | Sin medir | |

El código de esta versión iría en una rama nueva desde `9e43826`, sin tocar `extractor-y-asesor`.
