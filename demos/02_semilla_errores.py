"""Demo 02 - Pieza semilla con errores de diseño (historial).

Crea un documento NUEVO con una pieza sana y luego la rompe cambiando
parámetros aguas arriba, como haría un diseñador. Tras cada cambio toma
una "foto" de lo que la API reporta: estado de salud y mensaje de cada
operación. Responde: ¿la API avisa cuando una operación falla?, ¿con qué
mensaje?, ¿se ve la propagación a las operaciones que dependen de ella?

Deja el documento con errores a propósito (para la demo 03).
Escribe: un documento nuevo sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def construir_semilla_errores():
    diseno = nuevo_diseno_parametrico()
    raiz = diseno.rootComponent
    usuario = diseno.userParameters
    extrusiones = raiz.features.extrudeFeatures
    plano = raiz.xYConstructionPlane
    nuevo = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    corte = adsk.fusion.FeatureOperations.CutFeatureOperation
    eje_z = V(0, 0, 1)
    fallos = []

    for nombre, expresion in [('base_x', '60 mm'), ('base_y', '40 mm'), ('base_z', '20 mm'),
                              ('r_esquina', '3 mm'), ('ranura_x', '40 mm'),
                              ('ranura_ancho', '8 mm'), ('ranura_prof', '8 mm'),
                              ('r_ranura', '2 mm')]:
        usuario.add(nombre, VAL(expresion), 'mm', '')

    def extruir(nombre, boceto, profundidad, operacion):
        operacion_nueva = extrusiones.addSimple(boceto.profiles.item(0), VAL('-' + profundidad), operacion)
        operacion_nueva.name = nombre
        return operacion_nueva

    boceto = raiz.sketches.add(plano)
    boceto.name = 'BocetoBase'
    fallos += rectangulo(boceto, 0, 0, 60, 40, ancho='base_x', alto='base_y', anclar_origen=True)
    extruir('Base', boceto, 'base_z', nuevo)
    redondear(raiz, aristas_rectas_paralelas(cuerpo_principal(diseno), eje_z),
              'r_esquina', 'RedondeoExterior')

    boceto = raiz.sketches.add(plano)
    boceto.name = 'BocetoRanura'
    fallos += rectangulo(boceto, 40, 10, 48, 30, ancho='ranura_ancho', alto='20 mm',
                         pos_x='ranura_x', pos_y='10 mm')
    ranura = extruir('Ranura', boceto, 'ranura_prof', corte)
    redondear(raiz, aristas_internas_de(ranura, eje_z), 'r_ranura', 'RedondeoRanura')

    # Boceto sin cotas ni restricciones: Fusion no lo marca como error.
    boceto = raiz.sketches.add(plano)
    boceto.name = 'BocetoSuelto'
    boceto.sketchCurves.sketchCircles.addByCenterRadius(P(1.0, 2.0, 0), 0.2)
    extruir('AgujeroSuelto', boceto, '3 mm', corte)

    fotos = []

    def foto(etiqueta, excepcion=None):
        filas = recorrer_historial(diseno)
        fotos.append({
            'etiqueta': etiqueta,
            'excepcion_al_cambiar': excepcion,
            'salud': resumen_salud(filas),
            'no_sanos': [{k: f[k] for k in ('indice', 'nombre', 'tipo', 'salud', 'mensaje')}
                         for f in filas if f['salud'] != 'Healthy'],
        })

    def cambiar(nombre, expresion):
        """Cambia un parámetro como lo haría el usuario. Devuelve la excepción, si hubo."""
        try:
            usuario.itemByName(nombre).expression = expresion
            return None
        except Exception as error:
            return str(error).splitlines()[0]

    foto('pieza sana')

    foto('r_esquina = 30 mm (redondeo mayor que media pieza)', cambiar('r_esquina', '30 mm'))
    foto('r_esquina restaurado a 3 mm', cambiar('r_esquina', '3 mm'))

    foto('r_ranura = 6 mm (radio mayor que media ranura)', cambiar('r_ranura', '6 mm'))
    foto('r_ranura restaurado a 2 mm', cambiar('r_ranura', '2 mm'))

    try:
        ranura.timelineObject.isSuppressed = True
        foto('operación Ranura suprimida')
        ranura.timelineObject.isSuppressed = False
        foto('operación Ranura reactivada')
    except Exception as error:
        foto('suprimir Ranura lanzó excepción', str(error).splitlines()[0])

    # Se deja así: la ranura queda fuera de la pieza y arrastra a su redondeo.
    foto('ranura_x = 100 mm (la ranura sale de la pieza)', cambiar('ranura_x', '100 mm'))

    resumen = ['Documento nuevo: {}'.format(diseno.parentDocument.name),
               'Fallos al construir: {}'.format(fallos or 'ninguno')]
    for f in fotos:
        resumen.append('- {}: {}{}'.format(
            f['etiqueta'], f['salud'],
            '  [excepción: {}]'.format(f['excepcion_al_cambiar']) if f['excepcion_al_cambiar'] else ''))
        for fila in f['no_sanos']:
            resumen.append('    #{indice} {nombre} ({tipo}) {salud}: {mensaje}'.format(**fila))
    return {'resumen': resumen, 'documento': diseno.parentDocument.name, 'fallos': fallos, 'fotos': fotos}


result = construir_semilla_errores()
