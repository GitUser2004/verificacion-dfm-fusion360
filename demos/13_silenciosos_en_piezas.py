"""Demo 13 - Los errores silenciosos sobre las piezas de ejemplo.

Repite los 14 errores de la demo 11, pero sobre las tres piezas de piezas.py
(eje torneado, soporte fresado y soporte impreso) en vez del bloque de prueba,
cambiando solo sus propios parámetros. No todos los errores tienen sentido en
todas las piezas: los que no se pueden producir quedan en NO_APLICA con el
motivo.

Cada imagen va a la carpeta de su error, con el mismo nombre que la lámina de
la demo 11:
  capturas/por_error/<NN_error>/crudas/<pieza>_antes.png y _despues.png
  capturas/por_error/<NN_error>/crudas/<pieza>.json   (lo que dice Fusion y lo medido)
Después, `python capturas/anotar.py por_error` arma las láminas.

ARGS: pieza=eje|soporte|impreso, error=<NN_clave> para filtrar;
      conservar=<NN_clave>/<pieza> deja abierto ese documento.
Escribe: documentos nuevos que cierra sin guardar, imágenes PNG y JSON.
"""

import json

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

RAIZ_ERRORES = os.path.join(os.path.dirname(DEMOS_DIR), 'capturas', 'por_error')

CORTE_EXTREMO = {'direccion': (0.25, 1.0, 0.35), 'objetivo_mm': (102, 0, 0), 'ancho_mm': 50, 'corte': True}
CORTE_RANURA = {'direccion': (0.25, 1.0, 0.35), 'objetivo_mm': (28.5, 0, 0), 'ancho_mm': 62, 'corte': True}
CERCA_RANURA = {'direccion': (0.35, -1.0, 0.7), 'objetivo_mm': (28.5, 0, 0), 'ancho_mm': 45}
DESDE_ARRIBA = (0.5, -0.7, 1.6)
DESDE_DENTRO = (0.9, 1.35, 1.1)   # soporte impreso visto desde el lado del nervio

# (carpeta del error, pieza, título, constructor, pasos, resaltar, opacidad, vista, explicación)
CASOS = [
    # ---------------------------------------------------------- eje torneado
    ('01_pared_micra', 'eje', 'Eje: pared de 0.001 mm alrededor del agujero axial', construir_eje,
     [('d_agujero', '10 mm', 'antes'), ('d_agujero', '19.998 mm', 'despues')], 'separacion', None,
     CORTE_EXTREMO,
     'Vista en corte. El agujero axial de 19.998 mm en el extremo de 20 mm deja una pared de una micra.'),
    ('03_rendija_micra', 'eje', 'Eje: ranura de salida de 0.001 mm de ancho', construir_eje,
     [('ranura_ancho', '3 mm', 'antes'), ('ranura_ancho', '0.001 mm', 'despues')], 'separacion', None,
     CERCA_RANURA,
     'La ranura de salida queda reducida a un corte de una micra: ningún inserto entra ahí.'),
    ('09_pieza_partida', 'eje', 'Eje: la ranura de salida parte el eje', construir_eje,
     [('ranura_prof', '1.5 mm', 'antes'), ('ranura_prof', '15 mm', 'despues')], 'partida', None, VISTA,
     'Con 15 mm de profundidad la ranura llega al eje de giro y el eje queda en dos cuerpos.'),
    ('10_sin_efecto', 'eje', 'Eje: chavetero que no corta nada', construir_eje,
     [('chavetero_prof', '4 mm', 'antes'), ('chavetero_prof', '-2 mm', 'despues')], None, None, VISTA,
     'Con profundidad negativa el plano del chavetero queda fuera del eje y la operación no corta '
     'nada. En esta pieza Fusion sí avisa ("No target body"): no es silencioso.'),
    ('11_pared_desaparece', 'eje', 'Eje: el agujero axial se come el extremo', construir_eje,
     [('d_agujero', '10 mm', 'antes'), ('d_agujero', '20 mm', 'despues')], None, None, VISTA,
     'Con el agujero del mismo diámetro que el extremo, los últimos 30 mm del eje desaparecen.'),
    ('12_cota_negativa', 'eje', 'Eje: ancho de ranura negativo', construir_eje,
     [('ranura_ancho', '3 mm', 'antes'), ('ranura_ancho', '-3 mm', 'despues')], 'vacio', None, CORTE_RANURA,
     'Con -3 mm el rectángulo de la ranura se dibuja hacia el otro lado: la ranura deja el '
     'cilindro de 30 mm y se mete en el hombro de 40 mm. Fusion no avisa y la pieza cambia '
     '(17 a 19 caras).'),
    ('13_redondeo_excesivo', 'eje', 'Eje: redondeo de hombro de 10 mm', construir_eje,
     [('r_hombro', '1 mm', 'antes'), ('r_hombro', '10 mm', 'despues')], None, None, VISTA,
     'Un radio igual a la altura del escalón (10 mm) se come el hombro entero.'),
    ('14_boceto_espejo', 'eje', 'Eje: el parámetro vuelve a su valor y la pieza no', construir_eje,
     [('ranura_prof', '1.5 mm', 'antes'), ('ranura_prof', '15 mm', None), ('ranura_prof', '1.5 mm', 'despues')],
     'vacio', None, CORTE_RANURA,
     'Vista en corte. Tras pasar por 15 mm y volver a 1.5 mm, la ranura de salida queda enterrada '
     'como un anillo hueco.'),
    # ------------------------------------------------------- soporte fresado
    ('01_pared_micra', 'soporte', 'Soporte: agujero a 0.001 mm del borde', construir_soporte,
     [('margen_agujero', '10 mm', 'antes'), ('margen_agujero', '3.001 mm', 'despues')], 'separacion', None,
     VISTA, 'Los agujeros D6 quedan a una micra de las caras exteriores.'),
    ('02_suelo_micra', 'soporte', 'Soporte: suelo de 0.001 mm en la caja', construir_soporte,
     [('caja_prof', '10 mm', 'antes'), ('caja_prof', '19.999 mm', 'despues')], 'separacion', None,
     DESDE_ARRIBA, 'La caja de 19.999 mm en una placa de 20 mm deja un suelo de una micra.'),
    ('04_agujero_tangente', 'soporte', 'Soporte: agujeros tangentes al borde', construir_soporte,
     [('margen_agujero', '10 mm', 'antes'), ('margen_agujero', '3 mm', 'despues')], 'no_variedad', None,
     VISTA, 'Con margen igual al radio, cada agujero toca las caras exteriores en una línea (tubos rojos).'),
    ('05_agujeros_tangentes', 'soporte', 'Soporte: agujeros del patrón tangentes entre sí', construir_soporte,
     [('paso_y', '40 mm', 'antes'), ('paso_y', '6 mm', 'despues')], 'no_variedad', 0.45, VISTA,
     'Con paso igual al diámetro, los agujeros del patrón se tocan en una línea (tubos rojos).'),
    ('08_filo', 'soporte', 'Soporte: agujero que rompe el borde y deja un filo', construir_soporte,
     [('paso_x', '80 mm', 'antes'), ('paso_x', '87.2 mm', 'despues')], 'filo', None, (1.0, -0.6, 1.4),
     'Los agujeros de la derecha cortan la cara exterior y dejan filos de material de unos 21°.'),
    ('09_pieza_partida', 'soporte', 'Soporte: el agujero suelta la esquina', construir_soporte,
     [('margen_agujero', '10 mm', 'antes'), ('margen_agujero', '2.5 mm', 'despues')], 'partida', None, VISTA,
     'Con margen menor que el radio, cada agujero corta una esquina y la deja como cuerpo suelto.'),
    ('10_sin_efecto', 'soporte', 'Soporte: caja que no corta nada', construir_soporte,
     [('caja_prof', '10 mm', 'antes'), ('caja_prof', '-5 mm', 'despues')], None, None, VISTA,
     'Con profundidad negativa la caja se extruye hacia arriba, fuera de la placa. Fusion sí avisa: '
     '"No target body" en la caja y aristas perdidas en su redondeo.'),
    ('11_pared_desaparece', 'soporte', 'Soporte: dos agujeros se funden en uno', construir_soporte,
     [('paso_y', '40 mm', 'antes'), ('paso_y', '4 mm', 'despues')], None, None, VISTA,
     'Con paso menor que el diámetro, los agujeros del patrón se solapan y forman un solo hueco.'),
    ('12_cota_negativa', 'soporte', 'Soporte: ancho de caja negativo', construir_soporte,
     [('caja_x', '50 mm', 'antes'), ('caja_x', '-50 mm', 'despues')], None, None, VISTA,
     'El parámetro dice -50 mm y la caja sale igual que con +50 mm.'),
    ('13_redondeo_excesivo', 'soporte', 'Soporte: redondeo de 15 mm en una caja de 30 mm', construir_soporte,
     [('r_caja', '4 mm', 'antes'), ('r_caja', '15 mm', 'despues')], None, None, DESDE_ARRIBA,
     'Un radio igual a media caja convierte sus extremos en semicírculos y borra caras.'),
    ('14_boceto_espejo', 'soporte', 'Soporte: el parámetro vuelve a su valor y la pieza no', construir_soporte,
     [('caja_y', '30 mm', 'antes'), ('caja_y', '60 mm', None), ('caja_y', '30 mm', 'despues')], None, None,
     DESDE_ARRIBA, 'La caja pasa por 60 mm (su cota de posición vale 0) y al volver a 30 mm el boceto resuelve '
     'la solución espejo: la caja queda en el borde de la placa, medio fuera. Fusion avisa solo '
     'de dos aristas perdidas en el redondeo, no de que la caja cambió de sitio.'),
    # ------------------------------------------------------ soporte impreso
    ('01_pared_micra', 'impreso', 'Impreso: nervio de 0.001 mm', construir_impreso,
     [('nervio_esp', '1.6 mm', 'antes'), ('nervio_esp', '0.001 mm', 'despues')], 'separacion', None, DESDE_DENTRO,
     'El nervio queda como una lámina de una micra: ninguna boquilla lo imprime.'),
    ('02_suelo_micra', 'impreso', 'Impreso: base de 0.001 mm', construir_impreso,
     [('base_esp', '4 mm', 'antes'), ('base_esp', '0.001 mm', 'despues')], 'separacion', None, DESDE_DENTRO,
     'La base que apoya en la cama queda de una micra de espesor.'),
    ('03_rendija_micra', 'impreso', 'Impreso: ventana de 0.001 mm', construir_impreso,
     [('ventana_ancho', '4 mm', 'antes'), ('ventana_ancho', '0.001 mm', 'despues')], 'separacion', None, VISTA,
     'La ventana de la pared queda como una rendija de una micra, que la impresión cierra.'),
    ('04_agujero_tangente', 'impreso', 'Impreso: agujero vertical tangente al borde', construir_impreso,
     [('d_pin', '3 mm', 'antes'), ('d_pin', '12 mm', 'despues')], 'no_variedad', None, DESDE_DENTRO,
     'Con 12 mm de diámetro el agujero toca la cara exterior en una línea (tubo rojo).'),
    ('08_filo', 'impreso', 'Impreso: agujero que rompe el borde y deja un filo', construir_impreso,
     [('d_pin', '3 mm', 'antes'), ('d_pin', '12.5 mm', 'despues')], 'filo', None, DESDE_DENTRO,
     'El agujero corta la cara exterior y deja filos de material muy agudos.'),
    ('11_pared_desaparece', 'impreso', 'Impreso: la ventana se come el agujero horizontal', construir_impreso,
     [('ventana_ancho', '4 mm', 'antes'), ('ventana_ancho', '32 mm', 'despues')], None, None, VISTA,
     'La ventana crece hasta alcanzar el agujero horizontal y el extremo de la pared: desaparecen.'),
    ('12_cota_negativa', 'impreso', 'Impreso: ancho de ventana negativo', construir_impreso,
     [('ventana_ancho', '4 mm', 'antes'), ('ventana_ancho', '-4 mm', 'despues')], None, None, VISTA,
     'Con -4 mm el rectángulo de la ventana se dibuja hacia el otro lado de su cota: la ventana '
     'se corre 4 mm a la izquierda. Fusion no avisa.'),
]

# Combinaciones que no se pueden producir cambiando solo los parámetros de la pieza.
NO_APLICA = {
    ('02_suelo_micra', 'eje'): 'el único agujero ciego (el axial) termina en punta cónica, no en un suelo plano',
    ('03_rendija_micra', 'soporte'): 'la caja tiene esquinas redondeadas de 4 mm: un ancho menor que 8 mm hace fallar el redondeo',
    ('04_agujero_tangente', 'eje'): 'no hay agujeros cerca de una cara exterior',
    ('05_agujeros_tangentes', 'eje'): 'tiene un solo agujero',
    ('05_agujeros_tangentes', 'impreso'): 'sus dos agujeros son perpendiculares y están lejos',
    ('06_tapa_en_el_borde', 'eje'): 'no hay una tapa sobre una caja',
    ('06_tapa_en_el_borde', 'soporte'): 'no hay una tapa sobre una caja',
    ('06_tapa_en_el_borde', 'impreso'): 'no hay una tapa sobre una caja',
    ('07_vacio_interno', 'eje'): 'solo aparece por el salto del boceto (ver 14)',
    ('07_vacio_interno', 'soporte'): 'ninguna operación cierra la caja',
    ('07_vacio_interno', 'impreso'): 'ninguna operación encierra un hueco',
    ('08_filo', 'eje'): 'el único caso sería un plano en el eje, que es un rasgo normal de torneado, no un defecto',
    ('09_pieza_partida', 'impreso'): 'los cortes tienen posición fija y siempre queda unido por la base',
    ('10_sin_efecto', 'impreso'): 'sus uniones no tienen un parámetro de altura que se pueda invertir',
    ('13_redondeo_excesivo', 'impreso'): 'no tiene redondeos',
    ('14_boceto_espejo', 'impreso'): 'ninguna cota de posición depende de un parámetro que pueda pasar por cero',
}


def silenciosos_en_piezas():
    cfg = cfg_desde_args(ARGS)
    pieza, error, conservar = ARGS.get('pieza'), ARGS.get('error'), ARGS.get('conservar')
    os.makedirs(RAIZ_ERRORES, exist_ok=True)
    with open(os.path.join(RAIZ_ERRORES, 'no_aplica.json'), 'w', encoding='utf-8') as f:
        json.dump([{'error': e, 'pieza': p, 'motivo': m} for (e, p), m in NO_APLICA.items()],
                  f, indent=2, ensure_ascii=False)
    resumen, filas = [], []
    for caso in CASOS:
        carpeta_error, nombre_pieza, *resto = caso
        if (pieza and pieza != nombre_pieza) or (error and error != carpeta_error):
            continue
        crudas = os.path.join(RAIZ_ERRORES, carpeta_error, 'crudas')
        os.makedirs(crudas, exist_ok=True)
        clave = '{}/{}'.format(carpeta_error, nombre_pieza)
        fila = capturar_caso(tuple([clave] + resto), cfg, conservar, crudas, nombre_pieza)
        fila.update({'error_carpeta': carpeta_error, 'pieza': nombre_pieza})
        with open(os.path.join(crudas, nombre_pieza + '.json'), 'w', encoding='utf-8') as f:
            json.dump(fila, f, indent=2, ensure_ascii=False)
        filas.append(fila)
        resumen.append('== {}  {}'.format(clave, fila['titulo']))
        if fila.get('error'):
            resumen.append('   ERROR: ' + fila['error'].strip().splitlines()[-1])
        for e in fila.get('excepciones', []):
            resumen.append('   excepción al cambiar ' + e)
        for img in fila['imagenes']:
            resumen.append('   {:<8} Fusion: {} | rojo: {} | alertas: {} | huella {}'.format(
                img['etiqueta'], '; '.join(img['fusion']) or 'sano', img['resaltado'] or '-',
                '; '.join(img['alertas']) or '-', img['huella']))
    return {'resumen': resumen, 'casos': filas}


result = silenciosos_en_piezas()
