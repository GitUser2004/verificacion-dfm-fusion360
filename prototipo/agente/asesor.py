"""El asesor: el motor elige; el modelo solo desempata.

El motor rastreó la violación y dejó una lista de candidatos, cada uno con la
acción que hace falta ('aumentar' o 'reducir', medida, no supuesta) y cuánto
cambia la medida al moverlo un 1 %. Gana el de más efecto. Solo si varios
quedan empatados se le pregunta al modelo, y solo entre ellos. Las
explicaciones son del motor. Si el modelo falla o inventa, gana el primero.
"""
from .modelos import Respaldo

EMPATE = 0.05   # a menos de un 5 % del mejor, el efecto es prácticamente el mismo

SISTEMA = ('Eres un asistente de diseño para mecanizado CNC en Fusion 360. Recibes una violación de regla y '
           'varios parámetros que la corrigen por igual. Elige el que mejor respeta la intención del diseño, '
           'según su nombre, su comentario y la operación de donde sale. Elige solo de la lista. '
           'Responde solo con JSON.')

ESQUEMA = {'type': 'object', 'additionalProperties': False, 'required': ['parametro'],
           'properties': {'parametro': {'type': 'string'}}}


def asesorar(modelo, violacion, candidatos, notas=''):
    """violacion: dict (Violacion.resumen()); candidatos: [{'parametro': ..., 'cambio_por_1pct': ..., ...}]."""
    if not candidatos:   # una esquina viva no tiene parámetro de radio: solo se aconseja
        return {'parametro': None, 'fuente': 'motor',
                'explicacion': 'Ningún parámetro controla esta medida; hace falta una operación nueva.'}

    def efecto(c):
        return abs(c.get('cambio_por_1pct') or 0)
    mayor = max(map(efecto, candidatos))
    empatados = [c for c in candidatos if efecto(c) >= mayor * (1 - EMPATE)]
    nombres = [c['parametro'] for c in empatados]
    if len(nombres) == 1:   # no hay nada que elegir: no se gasta una llamada
        texto = 'Es el único que mueve esta medida.' if len(candidatos) == 1 else 'Es el que más mueve esta medida.'
        return {'parametro': nombres[0], 'fuente': 'motor', 'explicacion': texto}
    texto = 'Mueven la medida por igual: {}.'.format(', '.join(nombres))
    try:
        r = modelo.pedir(SISTEMA, {'violacion': violacion, 'candidatos': empatados, 'notas': notas}, ESQUEMA)
        if r.get('parametro') in nombres:   # el motor revisa al modelo
            return {'parametro': r['parametro'], 'fuente': type(modelo).__name__, 'explicacion': texto}
        error = 'parámetro fuera de la lista: {!r}'.format(r.get('parametro'))
    except Exception as e:
        error = repr(e)
    r = Respaldo().pedir(SISTEMA, {'candidatos': empatados}, ESQUEMA)
    return {'parametro': r['parametro'], 'fuente': 'respaldo', 'explicacion': texto, 'error': error}
