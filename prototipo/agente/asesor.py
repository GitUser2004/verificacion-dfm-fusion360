"""El asesor: una sola llamada al modelo, con el trabajo duro ya hecho por el motor.

El motor rastreó la violación y dejó una lista de parámetros candidatos, cada
uno con la acción que hace falta ('aumentar' o 'reducir', medida, no supuesta).
El modelo solo elige uno y explica. El motor revisa la elección: si el modelo
falla o inventa un parámetro, se usa el primer candidato; si su explicación
contradice la acción medida o menciona medidas (las calcula el motor), se descarta.
"""
import re

from .modelos import Respaldo

SISTEMA = ('Eres un asistente de diseño para mecanizado CNC en Fusion 360. Recibes una violación de regla y '
           'una lista de parámetros candidatos que el motor ya rastreó. Elige el candidato que mejor respeta '
           'la intención del diseño y explícalo en una frase corta en español. Cada candidato trae la acción '
           'correcta (aumentar o reducir): respétala. Elige solo de la lista y no menciones números. '
           'Responde solo con JSON.')

ESQUEMA = {'type': 'object', 'additionalProperties': False, 'required': ['parametro', 'explicacion'],
           'properties': {'parametro': {'type': 'string'}, 'explicacion': {'type': 'string'}}}


OPUESTAS = {'aumentar': r'\b(reduc|redu[zc]|disminu|baj[ae]|acort)', 'reducir': r'\b(aument|sub[ie]|agrand|alarg|increment)'}


CON_MEDIDA = re.compile(r'\d+[.,]\d+|\d\s*(mm|cm|%|°)')   # 'l3' o 'd1' sí se permiten


def contradice(explicacion, accion):
    """¿La frase manda hacer lo contrario? Mira el primer verbo de cambio: 'reducir X para aumentar Y' es válida."""
    if accion not in OPUESTAS:
        return False
    propia = re.search(OPUESTAS['reducir' if accion == 'aumentar' else 'aumentar'], explicacion.lower())
    opuesta = re.search(OPUESTAS[accion], explicacion.lower())
    return bool(opuesta and (not propia or opuesta.start() < propia.start()))


def asesorar(modelo, violacion, candidatos, notas=''):
    """violacion: dict (Violacion.resumen()); candidatos: [{'parametro': ..., ...}] ya ordenados por el motor."""
    if not candidatos:   # una esquina viva no tiene parámetro de radio: solo se aconseja
        return {'parametro': None, 'fuente': 'motor',
                'explicacion': 'Ningún parámetro controla esta medida; hace falta una operación nueva.'}
    nombres = [c['parametro'] for c in candidatos]
    if len(nombres) == 1:   # no hay nada que elegir: no se gasta una llamada
        return {'parametro': nombres[0], 'fuente': 'motor', 'explicacion': 'Es el único parámetro que mueve esta medida.'}
    error = None
    try:
        r = modelo.pedir(SISTEMA, {'violacion': violacion, 'candidatos': candidatos, 'notas': notas}, ESQUEMA)
        if r.get('parametro') in nombres:   # el motor revisa al modelo
            accion = candidatos[nombres.index(r['parametro'])].get('accion')
            if contradice(r['explicacion'], accion) or CON_MEDIDA.search(r['explicacion']):
                r = dict(r, explicacion='', descartada=r['explicacion'])
            return dict(r, fuente=type(modelo).__name__)
        error = 'parámetro fuera de la lista: {!r}'.format(r.get('parametro'))
    except Exception as e:
        error = repr(e)
    r = Respaldo().pedir(SISTEMA, {'candidatos': candidatos}, ESQUEMA)
    return dict(r, fuente='respaldo', error=error)
