"""Demo 09 - Devolver un parámetro a su valor no siempre devuelve la pieza.

Caso mínimo sobre el eje torneado de piezas.py. La ranura de salida es un
rectángulo de boceto, totalmente restringido, cuya posición radial está
acotada desde el eje como 'd1/2 - ranura_prof'.

  1. ranura_prof = 1.5 mm   pieza original
  2. ranura_prof = 15 mm    la cota de posición vale 0; la ranura parte el eje
  3. ranura_prof = 1.5 mm   mismo valor que al principio

En el paso 3 el boceto resuelve al otro lado del eje (solución espejo, igual
de válida para las restricciones) y la ranura queda como un anillo hueco
enterrado dentro del eje. Fusion marca todo sano y el boceto sigue
"totalmente restringido".

La demo compara además con un viaje que no llega a cero (14.999 mm) y prueba
si un recálculo completo lo arregla.

ARGS: conservar=true deja abierto el documento del caso roto.
Escribe: documentos nuevos que cierra sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def estado_del_eje(diseno, etiqueta):
    raiz = diseno.rootComponent
    boceto = raiz.sketches.itemByName('BocetoRanuraSalida')
    radios = sorted({round(l.startSketchPoint.geometry.y * 10.0, 3)
                     for l in boceto.sketchCurves.sketchLines} |
                    {round(l.endSketchPoint.geometry.y * 10.0, 3)
                     for l in boceto.sketchCurves.sketchLines})
    _, alertas = indicadores_geometricos(diseno, reglas_de('torneado'))
    return {
        'paso': etiqueta,
        'ranura_prof': diseno.userParameters.itemByName('ranura_prof').expression,
        'huella': huella_del_diseno(diseno),
        'rectangulo_de_la_ranura_y_mm': radios,
        'boceto_totalmente_restringido': boceto.isFullyConstrained,
        'fusion': aviso_de_fusion(diseno),
        'alertas': alertas,
        'reglas': sorted({v['regla'] for v in revisar_proceso('torneado', diseno) if v['nivel'] != 'info'}),
    }


def viaje(valor_intermedio, conservar):
    diseno = nuevo_diseno_parametrico()
    pasos = []
    try:
        construir_eje(diseno)
        p = diseno.userParameters.itemByName('ranura_prof')
        pasos.append(estado_del_eje(diseno, 'original'))
        p.expression = valor_intermedio
        pasos.append(estado_del_eje(diseno, 'ida'))
        p.expression = '1.5 mm'
        pasos.append(estado_del_eje(diseno, 'vuelta'))
        if pasos[-1]['huella'] != pasos[0]['huella']:
            diseno.computeAll()
            pasos.append(estado_del_eje(diseno, 'tras recalcular todo'))
            # ¿Y forzando la cota por un valor intermedio seguro?
            p.expression = '1 mm'
            p.expression = '1.5 mm'
            pasos.append(estado_del_eje(diseno, 'tras pasar por 1 mm'))
    finally:
        if not conservar:
            seguro(lambda: diseno.parentDocument.close(False))
    return pasos


def revertir_no_restaura():
    conservar = bool(ARGS.get('conservar'))
    casos = {'14.999 mm': viaje('14.999 mm', False), '15 mm': viaje('15 mm', conservar)}
    resumen = []
    for intermedio, pasos in casos.items():
        igual = pasos[2]['huella'] == pasos[0]['huella']
        resumen.append('== ida a ranura_prof = {} y vuelta a 1.5 mm: {}'.format(
            intermedio, 'la pieza vuelve a ser la misma' if igual else 'LA PIEZA NO VUELVE A SER LA MISMA'))
        for paso in pasos:
            resumen.append('   {:<22} {:<10} huella {}  rectángulo en y = {}'.format(
                paso['paso'], paso['ranura_prof'], paso['huella'], paso['rectangulo_de_la_ranura_y_mm']))
            resumen.append('   {:<22} Fusion: {}; boceto restringido: {}; geometría: {}; reglas: {}'.format(
                '', '; '.join(paso['fusion']) or 'sano', paso['boceto_totalmente_restringido'],
                '; '.join(paso['alertas']) or '-', ', '.join(paso['reglas']) or '-'))
    return {'resumen': resumen, 'casos': casos}


result = revertir_no_restaura()
