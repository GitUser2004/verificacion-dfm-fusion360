"""Umbrales configurables: qué se puede cambiar, entre qué valores y con qué respaldo.

El motor es quien acepta o rechaza un cambio; de dónde venga (el diseñador, el
modelo de lenguaje, un archivo) no importa. Fuentes completas y su grado de
confianza: docs/validacion_reglas.md, secciones 3 y 9.
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Umbral:
    nombre: str
    nivel: str          # lo que emite la regla que lo usa: 'aviso' | 'violacion'
    minimo: float       # fuera de [minimo, maximo] se rechaza: no describe un fresado de 3 ejes
    maximo: float
    fuentes: tuple      # rango que dan las fuentes; fuera de él se acepta, pero se dice
    respaldo: str
    fraccion: bool = False


UMBRALES = {
    'relacion_max': Umbral('Cavidad: profundidad / ancho', 'aviso', 1.5, 10, (3, 5),
                           'Hubs 4, Xometry 3 a 5, SolidWorks 3'),
    'radio_por_profundidad': Umbral('Radio interno recomendado / profundidad', 'aviso', 1 / 20, 1, (1 / 5, 1 / 3),
                                    'Hubs 1/3, SendCutSend 1/5', True),
    'radio_por_profundidad_limite': Umbral('Radio interno mínimo / profundidad', 'violacion', 1 / 20, 1, (1 / 6, 1 / 5),
                                           'CNCCookbook 1/6, SendCutSend 1/5', True),
    'fresa_por_radio_max': Umbral('Diámetro de fresa / radio interno', 'aviso', 1, 2, (1.5, 1.6),
                                  'Sandvik 1.5, Xometry y Weinberg 1.54, Autodesk 1.6'),
    'relacion_agujero_max': Umbral('Agujero: profundidad / diámetro', 'aviso', 1.5, 20, (2.75, 4),
                                   'SolidWorks 2.75, NPTEL 3, Hubs y Xometry 4'),
    'relacion_agujero_limite': Umbral('Agujero: profundidad / diámetro', 'violacion', 2, 40, (8, 10),
                                      'SendCutSend 8, Hubs y CNCCookbook 10; hasta 40 con broca especial'),
    'profundidad_por_fresa_max': Umbral('Cavidad: profundidad / diámetro de fresa', 'aviso', 2, 15, (5, 10),
                                        'CNCCookbook: 5 en acero, 10 en aluminio'),
    'agujero_diametro_min_mm': Umbral('Agujero: diámetro mínimo (mm)', 'violacion', 0.5, 6, (2.5, 3),
                                      'Xometry 2.5, SolidWorks 3'),
    'agujero_diametro_recomendado_mm': Umbral('Agujero: diámetro recomendado (mm)', 'aviso', 0.5, 6, (2.5, 3),
                                              'NPTEL y SolidWorks 3'),
    # el extractor mide paredes hasta 2 mm (PARED_INTERES_MM): el máximo no puede pasar de ahí
    'pared_min_mm': Umbral('Pared: espesor mínimo (mm)', 'violacion', 0.2, 2, (0.5, 0.8), 'RapidDirect, 6061: 0.5'),
    'pared_recomendada_mm': Umbral('Pared: espesor recomendado (mm)', 'aviso', 0.3, 2, (0.79, 0.8),
                                   'Xometry 0.794, RapidDirect 0.8'),
    'altura_pared_max': Umbral('Pared: altura / espesor recomendado', 'aviso', 3, 30, (8, 10),
                               'SendCutSend 8, Xometry 10'),
    'altura_pared_limite': Umbral('Pared: altura / espesor máximo', 'violacion', 5, 40, (15, 15),
                                  'RapidDirect: 15 sin apoyo'),
    'rosca_min': Umbral('Rosca: largo mínimo / diámetro', 'violacion', 0.8, 3, (1.2, 1.8),
                        'CNCCookbook 1.5; cálculo propio 1.2 a 1.8'),
    'rosca_recomendada': Umbral('Rosca: largo recomendado / diámetro', 'aviso', 1, 3, (2, 2), 'Nord-Lock: 2 en aluminio'),
}
DIAMETRO, ALCANCE = (0.2, 50.0), (0.5, 300.0)   # mm
ALCANCE_ESTIMADO = 3.0   # x diámetro, si no se sabe: las fresas DIN 6527 de Ø6 dan de 3 a 3.8


def con_ajustes(base, ajustes):
    """Umbrales del perfil más lo que cambió el diseñador."""
    u = dict(base, **ajustes)
    u['radio_herr_mm'] = min(f['diametro_mm'] for f in u['fresas']) / 2.0
    return u


def revisar_ajustes(base, ajustes):
    """(ajustes aceptados, [motivo de cada rechazo]). Sirve igual para una propuesta que para un archivo guardado."""
    buenos, rechazos = {}, []
    for clave, valor in ajustes.items():
        if clave != 'fresas' and clave not in UMBRALES:
            rechazos.append('{}: no es un umbral configurable'.format(clave))
        elif not _bien_formado(clave, valor):
            rechazos.append('{}: el valor no se entiende'.format(clave))
        elif clave == 'fresas':
            fresas = [f for f in valor if _fresa_valida(f, rechazos)]
            if fresas and len(fresas) == len(valor):
                buenos['fresas'] = sorted(fresas, key=lambda f: f['diametro_mm'])
        elif not UMBRALES[clave].minimo - 1e-9 <= valor <= UMBRALES[clave].maximo + 1e-9:
            m = UMBRALES[clave]
            rechazos.append('{} = {}: fuera de lo posible ({} a {})'.format(
                m.nombre, texto(clave, valor), texto(clave, m.minimo), texto(clave, m.maximo)))
        else:
            buenos[clave] = valor
    return {k: v for k, v in buenos.items() if not _igual(base[k], v)}, rechazos


def _bien_formado(clave, valor):
    """Los ajustes pueden venir de un archivo editado a mano."""
    def numero(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
    if clave != 'fresas':
        return numero(valor)
    return isinstance(valor, list) and all(
        isinstance(f, dict) and numero(f.get('diametro_mm')) and numero(f.get('alcance_mm')) for f in valor)


def _fresa_valida(f, rechazos):
    for campo, (minimo, maximo) in (('diametro_mm', DIAMETRO), ('alcance_mm', ALCANCE)):
        if not minimo <= f[campo] <= maximo:
            rechazos.append('Fresa de {:g} mm: {} de {:g} mm fuera de lo posible ({:g} a {:g})'.format(
                f['diametro_mm'], 'diámetro' if campo == 'diametro_mm' else 'alcance', f[campo], minimo, maximo))
            return False
    return True


def _igual(a, b):
    if isinstance(a, list):
        return sorted((f['diametro_mm'], f['alcance_mm']) for f in a) == \
            sorted((f['diametro_mm'], f['alcance_mm']) for f in b)
    return abs(a - b) < 1e-9


def texto(clave, valor):
    if clave == 'fresas':
        return ', '.join('Ø{:g} (alcance {:g}{})'.format(f['diametro_mm'], f['alcance_mm'],
                                                        ' estimado' if f.get('estimado') else '') for f in valor)
    if UMBRALES[clave].fraccion and 0 < valor < 1 and abs(1 / valor - round(1 / valor)) < 1e-6:
        return '1/{:.0f}'.format(1 / valor)
    return '{:.4g}'.format(valor)


def tabla(umbrales, ajustes=()):
    """Lo que ve el diseñador: valor vigente, nivel, respaldo y si lo cambió él."""
    filas = [{'clave': 'fresas', 'nombre': 'Fresas disponibles (mm)', 'nivel': 'violacion',
              'valor': texto('fresas', umbrales['fresas']), 'respaldo': 'Perfil de máquina',
              'cambiado': 'fresas' in ajustes}]
    return filas + [{'clave': k, 'nombre': m.nombre, 'nivel': m.nivel, 'valor': texto(k, umbrales[k]),
                     'respaldo': m.respaldo, 'cambiado': k in ajustes} for k, m in UMBRALES.items()]


def comparar(antes, ajustes):
    """Filas 'de -> a' con lo que conviene saber antes de aprobar."""
    filas = []
    for clave, valor in ajustes.items():
        nota = ''
        if clave == 'fresas':
            if any(f.get('estimado') for f in valor):
                nota = 'Alcance estimado en {:g} veces el diámetro (DIN 6527). Escríbelo si lo sabes.'.format(ALCANCE_ESTIMADO)
        else:
            a, b = UMBRALES[clave].fuentes
            if not a - 1e-9 <= valor <= b + 1e-9:
                nota = 'Las fuentes dan de {} a {}.'.format(texto(clave, a), texto(clave, b))
        nombre = 'Fresas disponibles (mm)' if clave == 'fresas' else UMBRALES[clave].nombre
        nivel = '' if clave == 'fresas' else UMBRALES[clave].nivel
        filas.append({'clave': clave, 'nombre': nombre, 'nivel': nivel, 'de': texto(clave, antes[clave]),
                      'a': texto(clave, valor), 'nota': nota})
    return filas
