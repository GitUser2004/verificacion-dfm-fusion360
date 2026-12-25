"""Convierte lo que escribe el diseñador en cambios de umbrales.

El modelo solo traduce: dice qué umbral es y copia el número como está escrito.
El motor convierte fracciones y pulgadas, descarta los números que no estén en
el texto, revisa los rangos (motor/umbrales.py) y muestra el cambio; el
diseñador lo aprueba. Así el modelo no puede inventar un umbral.

Sin modelo queda una lectura simple por palabras clave: es el respaldo y la
vara con la que se mide si el modelo aporta algo (demo_umbrales.py).
"""
import re

from motor.umbrales import ALCANCE_ESTIMADO, revisar_ajustes

# Nombres para el modelo: cortos y con el sentido puesto.
CLAVES = {
    'cavidad_aviso': 'relacion_max',
    'agujero_aviso': 'relacion_agujero_max',
    'agujero_limite': 'relacion_agujero_limite',
    'radio_recomendado': 'radio_por_profundidad',
    'radio_minimo': 'radio_por_profundidad_limite',
    'fresa_por_radio': 'fresa_por_radio_max',
}

SISTEMA = '''Traduces lo que escribe un diseñador mecánico a cambios de configuración de un verificador de fresado. \
Responde solo con JSON.

"umbrales": lista de cambios. Cada uno tiene "umbral" y "numero" (el número tal como lo escribió: "3", "3,5", "1/4").
- cavidad_aviso: cuántas veces el ancho puede medir de fondo una cavidad, bolsillo, caja o ranura.
- agujero_aviso: desde cuántos diámetros de fondo AVISAR en agujeros.
- agujero_limite: máximo de diámetros de fondo que se ACEPTA en agujeros o taladrado.
- radio_recomendado: radio de esquina RECOMENDADO, como fracción del fondo ("debería", "recomiendo").
- radio_minimo: radio de esquina OBLIGATORIO, como fracción del fondo ("nunca menos", "tiene que").
- fresa_por_radio: cuántas veces el radio de la esquina puede medir la fresa.

"fresas": las herramientas que menciona.
- "accion": "ninguna" si no habla de fresas; "agregar" si se suma a las que ya tiene ("también", "agrega", "compré"); \
"quitar" si solo deja de tenerla; "reemplazar" si dice cuáles usa o cambia una por otra.
- "lista": cada fresa con su "diametro" y su "alcance". Si no dice el alcance de esa fresa, "alcance" es "".

Reglas: copia solo números que estén en el texto. Las medidas de la pieza no son umbrales. Si no pide cambiar nada \
de esto, devuelve la lista vacía y "ninguna".'''

EJEMPLOS = [
    ('Uso una fresa de 7 mm con 21 mm de alcance y no quiero ranuras de más de 2 veces su ancho',
     {'umbrales': [{'umbral': 'cavidad_aviso', 'numero': '2'}],
      'fresas': {'accion': 'reemplazar', 'lista': [{'diametro': '7', 'alcance': '21'}]}}),
    ('La caja mide 45 mm de ancho', {'umbrales': [], 'fresas': {'accion': 'ninguna', 'lista': []}}),
    ('Además cuento con una de 5/16 de pulgada', {'umbrales': [], 'fresas': {
        'accion': 'agregar', 'lista': [{'diametro': '5/16', 'alcance': ''}]}}),
    ('Trabajo con una de 5 mm y una de 9 mm, esta con 27 de alcance', {'umbrales': [], 'fresas': {
        'accion': 'reemplazar', 'lista': [{'diametro': '5', 'alcance': ''}, {'diametro': '9', 'alcance': '27'}]}}),
]

_texto = {'type': 'string'}
ESQUEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['umbrales', 'fresas'],
    'properties': {
        'umbrales': {'type': 'array', 'maxItems': 6, 'items': {
            'type': 'object', 'additionalProperties': False, 'required': ['umbral', 'numero'],
            'properties': {'umbral': {'type': 'string', 'enum': list(CLAVES)}, 'numero': _texto}}},
        'fresas': {
            'type': 'object', 'additionalProperties': False, 'required': ['accion', 'lista'],
            'properties': {
                'accion': {'type': 'string', 'enum': ['ninguna', 'reemplazar', 'agregar', 'quitar']},
                'lista': {'type': 'array', 'maxItems': 8, 'items': {
                    'type': 'object', 'additionalProperties': False, 'required': ['diametro', 'alcance'],
                    'properties': {'diametro': _texto, 'alcance': _texto}}}}}}}

PALABRAS = {'medio': 1 / 2, 'media': 1 / 2, 'mitad': 1 / 2, 'tercio': 1 / 3, 'cuarto': 1 / 4, 'quinto': 1 / 5,
            'sexto': 1 / 6, 'séptimo': 1 / 7, 'octavo': 1 / 8, 'décimo': 1 / 10,
            'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6, 'siete': 7, 'ocho': 8,
            'nueve': 9, 'diez': 10, 'once': 11, 'doce': 12, 'quince': 15, 'veinte': 20, 'treinta': 30, 'cuarenta': 40}
_NUMERO = re.compile(r'(\d+)\s+(\d+)\s*/\s*(\d+)|(\d+)\s*[/:]\s*(\d+)|(\d+(?:[.,]\d+)?)(\s*%)?|([a-záéíóúñ]+)')
_PULGADA = re.compile(r'\s*("|”|(de\s+)?(pulgadas?|pulg\b|plg\b|in\b))')
_MM = re.compile(r'\s*(mm\b|mil[ií]metro)')
_EN_LISTA = re.compile(r'\s*(,|y|o|,\s*y|e)\s*')
_CON_UNIDAD = re.compile(r'\s+(pulgada|mil[ií]metro|mm\b|vez\b|veces\b|di[aá]metro|a\s+(un|\d))')


def numeros(texto, sueltos=False):
    """Los números escritos en un texto, como [(valor, milímetros por unidad)]. Entiende decimales con coma,
    fracciones ('1 1/4'), porcentajes, palabras y pulgadas.

    'una fresa' no es un 1, ni 'tres fresas' un 3: las palabras que cuentan cosas solo valen con una unidad
    detrás ('cinco veces'), o con sueltos=True. Si no, un número inventado pasaría por escrito."""
    hallados, t = [], texto.lower()
    for m in _NUMERO.finditer(t):
        entero, a, b, c, d, simple, por_ciento, palabra = m.groups()
        valor = None
        if entero and int(b):
            valor = int(entero) + int(a) / int(b)
        elif c and int(d):
            valor = int(c) / int(d)
        elif simple:
            valor = float(simple.replace(',', '.')) / (100 if por_ciento else 1)
        elif palabra in ('un', 'una', 'uno') and _CON_UNIDAD.match(t, m.end()):
            valor = 1
        elif palabra in PALABRAS and (PALABRAS[palabra] < 1 or sueltos or _CON_UNIDAD.match(t, m.end())):
            valor = PALABRAS[palabra]
        if valor is not None:
            hallados.append((valor, m.start(), m.end()))
    salida, siguiente = [], None   # de atrás hacia adelante: en '1/8, 1/4 y 1/2 pulgada' la unidad va al final
    for valor, inicio, fin in reversed(hallados):
        if _PULGADA.match(t, fin):
            escala = 25.4
        elif siguiente and not _MM.match(t, fin) and _EN_LISTA.fullmatch(t[fin:siguiente[0]]):
            escala = siguiente[1]
        else:
            escala = 1.0
        siguiente = (inicio, escala)
        salida.append((valor, escala))
    return salida[::-1]


def _del_texto(escrito, disponibles, rechazos):
    """(valor, escala) del número que copió el modelo, si de verdad está en el texto del diseñador."""
    leidos = numeros(escrito, sueltos=True)
    for n in disponibles:
        if len(leidos) == 1 and abs(leidos[0][0] - n[0]) < 1e-6:
            return n
    rechazos.append('"{}": ese número no está en tu texto'.format(escrito))
    return None


def a_ajustes(lectura, texto, vigentes):
    """Lo que devolvió el modelo -> (ajustes, rechazos). Aquí se decide; el modelo ya no interviene."""
    disponibles, ajustes, rechazos = numeros(texto), {}, []
    for c in lectura['umbrales']:
        n = _del_texto(c['numero'], disponibles, rechazos)
        if n:
            ajustes[CLAVES[c['umbral']]] = n[0]
    accion, nuevas = lectura['fresas']['accion'], []
    if accion != 'ninguna':
        for f in lectura['fresas']['lista']:
            d = _del_texto(f['diametro'], disponibles, rechazos)
            if not d:
                continue
            a = _del_texto(f['alcance'], disponibles, rechazos) if f['alcance'].strip() else None
            nuevas.append((round(d[0] * d[1], 4), round(a[0] * a[1], 4) if a else None))
    if nuevas:
        fresas = _fresas(accion, nuevas, vigentes['fresas'])
        if fresas:
            ajustes['fresas'] = fresas
        else:
            rechazos.append('Tiene que quedar al menos una fresa')
    buenos, fuera = revisar_ajustes(vigentes, ajustes)
    return buenos, rechazos + fuera


def _fresas(accion, nuevas, vigentes):
    antes = {f['diametro_mm']: f for f in vigentes}
    if accion == 'quitar':
        return [f for d, f in antes.items() if d not in {d for d, _ in nuevas}]
    salida = dict(antes) if accion == 'agregar' else {}
    for d, a in nuevas:
        if a is None and d in antes:
            salida[d] = antes[d]
        else:
            salida[d] = {'diametro_mm': d, 'alcance_mm': a if a is not None else round(d * ALCANCE_ESTIMADO, 2)}
            if a is None:
                salida[d]['estimado'] = True
    return list(salida.values())


def leer_sin_modelo(texto):
    """Lectura por palabras clave, con el mismo formato que el modelo. Una frase, un sentido: no pretende más."""
    t = texto.lower()
    n = r'(\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)'
    umbrales = []
    for patron, umbral in ((r'(?:cavidad|bolsillo|caja|ranura)\w*\D*?' + n, 'cavidad_aviso'),
                           (r'(?:agujero|taladr|broca)\w*\D*?' + n, 'agujero_limite'),
                           (r'radio\w*\D*?' + n, 'radio_minimo')):
        m = re.search(patron, t)
        if m:
            umbrales.append({'umbral': umbral, 'numero': m[1]})
    fresas = []
    if 'fresa' in t:
        d = re.search(r'fresas?\D*?' + n, t)
        a = re.search(r'(?:alcance|llega|largo)\D*?' + n, t) or re.search(n + r'\s*(?:mm)?\s*de alcance', t)
        if d:
            fresas = [{'diametro': d[1], 'alcance': a[1] if a else ''}]
    accion = 'ninguna' if not fresas else 'agregar' if re.search(r'tambi[eé]n|agrega|suma|compr', t) else 'reemplazar'
    return {'umbrales': umbrales, 'fresas': {'accion': accion, 'lista': fresas}}


def configurar(modelo, texto, vigentes):
    """Devuelve {ajustes, rechazos, fuente}. Nada se aplica aquí: falta la aprobación del diseñador."""
    try:
        lectura, fuente = modelo.pedir(SISTEMA, texto, ESQUEMA, EJEMPLOS), type(modelo).__name__
        ajustes, rechazos = a_ajustes(lectura, texto, vigentes)
    except Exception as e:   # sin modelo, o devolvió algo que no se entiende
        lectura, fuente = leer_sin_modelo(texto), 'respaldo'
        ajustes, rechazos = a_ajustes(lectura, texto, vigentes)
        return {'ajustes': ajustes, 'rechazos': rechazos, 'fuente': fuente, 'lectura': lectura, 'error': repr(e)}
    return {'ajustes': ajustes, 'rechazos': rechazos, 'fuente': fuente, 'lectura': lectura}
