"""El asesor: una sola llamada al modelo, con el trabajo duro ya hecho por el motor.

El motor rastreó la violación y dejó una lista de parámetros candidatos. El
modelo solo elige uno y explica. El motor revisa la elección; si el modelo
falla o inventa un parámetro, se usa el primer candidato.
"""
from .modelos import Respaldo

SISTEMA = ('Eres un asistente de diseño para mecanizado CNC en Fusion 360. Recibes una violación de regla y '
           'una lista de parámetros candidatos que el motor ya rastreó. Elige el candidato que mejor respeta '
           'la intención del diseño y explícalo en una frase. Elige solo de la lista y no calcules valores. '
           'Responde solo con JSON.')

ESQUEMA = {'type': 'object', 'additionalProperties': False, 'required': ['parametro', 'explicacion'],
           'properties': {'parametro': {'type': 'string'}, 'explicacion': {'type': 'string'}}}


def asesorar(modelo, violacion, candidatos, notas=''):
    """violacion: dict (Violacion.resumen()); candidatos: [{'parametro': ..., ...}] ya ordenados por el motor."""
    if not candidatos:   # una esquina viva no tiene parámetro de radio: solo se aconseja
        return {'parametro': None, 'fuente': 'motor',
                'explicacion': 'Ningún parámetro controla esta medida; hace falta una operación nueva.'}
    nombres = [c['parametro'] for c in candidatos]
    error = None
    try:
        r = modelo.pedir(SISTEMA, {'violacion': violacion, 'candidatos': candidatos, 'notas': notas}, ESQUEMA)
        if r.get('parametro') in nombres:   # el motor revisa al modelo
            return dict(r, fuente=type(modelo).__name__)
        error = 'parámetro fuera de la lista: {!r}'.format(r.get('parametro'))
    except Exception as e:
        error = repr(e)
    r = Respaldo().pedir(SISTEMA, {'candidatos': candidatos}, ESQUEMA)
    return dict(r, fuente='respaldo', error=error)
