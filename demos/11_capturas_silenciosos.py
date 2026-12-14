"""Demo 11 - Capturas de los errores silenciosos.

Genera cada error silencioso en un documento nuevo, lo resalta y guarda una
imagen de la vista (Viewport.saveAsImageFileWithOptions: Fusion vuelve a
dibujar la vista en memoria, no hace falta ver la pantalla).

Para cada caso:
  1. construye la pieza sana (piezas.py) y la captura ("antes");
  2. cambia uno o más parámetros, como haría el diseñador;
  3. pinta de rojo las caras del defecto y, si está por dentro, deja el
     cuerpo semitransparente;
  4. guarda la imagen ("despues") junto con lo que dice Fusion [FUSION] y lo
     que miden los indicadores [CALCULO].

Los helpers de captura están en vistas.py (también los usa la demo 13).
Las imágenes sin rótulos quedan en capturas/silenciosos/crudas; el script
capturas/anotar.py (fuera de Fusion, con Pillow) les pone título y datos.

ARGS: solo=<clave> para un caso; conservar=<clave> deja abierto su documento.
Escribe: documentos nuevos que cierra sin guardar, e imágenes PNG.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

CARPETA = os.path.join(os.path.dirname(DEMOS_DIR), 'capturas', 'silenciosos', 'crudas')

# (clave, título, pieza, pasos, resaltar, opacidad, vista, qué mirar)
# pasos: (parámetro, valor, etiqueta de la captura o None)
CASOS = [
    ('pared_micra', 'Pared de 0.001 mm entre dos cajas', c_pared_entre_cajas,
     [('pared', '2 mm', 'antes'), ('pared', '0.001 mm', 'despues')], 'separacion', None, VISTA,
     'Las dos cajas quedan separadas por una pared de una micra (rojo). Fusion lo da por sano.'),
    ('suelo_micra', 'Suelo de 0.001 mm en una caja ciega', c_suelo,
     [('prof', '10 mm', 'antes'), ('prof', '19.999 mm', 'despues')], 'separacion', None, (0.5, -0.7, 1.6),
     'La caja parece pasante, pero le queda un suelo de una micra contra la cara inferior.'),
    ('rendija_micra', 'Caja de 0.001 mm de ancho', c_ancho_de_caja,
     [('ancho', '5 mm', 'antes'), ('ancho', '0.001 mm', 'despues')], 'separacion', None, VISTA,
     'Queda una rendija de una micra: ninguna herramienta entra ahí.'),
    ('agujero_tangente', 'Agujero tangente a la cara exterior', c_agujero_tangente,
     [('dist', '8 mm', 'antes'), ('dist', '4 mm', 'despues')], 'no_variedad', None, VISTA,
     'El agujero toca la cara exterior en una línea (tubo rojo): espesor cero, una arista '
     'compartida por cuatro caras.'),
    ('agujeros_tangentes', 'Dos agujeros tangentes entre sí', c_agujeros_que_se_tocan,
     [('paso', '12 mm', 'antes'), ('paso', '8 mm', 'despues')], 'no_variedad', 0.45, VISTA,
     'Los dos agujeros se tocan en una línea (tubo rojo): espesor cero, una arista compartida '
     'por cuatro caras.'),
    ('tapa_en_el_borde', 'Tapa apoyada solo en el borde de la caja', c_tapa_sobre_caja,
     [('lado', '20 mm', 'despues')], 'no_variedad', 0.35, VISTA,
     'La tapa mide lo mismo que la caja: tapa y bloque se unen solo por cuatro aristas de '
     'espesor cero (tubos rojos).'),
    ('vacio_interno', 'Vacío interno cerrado', c_tapa_sobre_caja,
     [('lado', '24 mm', 'despues')], 'vacio', 0.3, VISTA,
     'La tapa cierra la caja: queda una cavidad sellada (rojo) imposible de mecanizar.'),
    ('filo', 'Filo de 29° al romper la cara exterior', c_agujero_tangente,
     [('dist', '8 mm', 'antes'), ('dist', '3.5 mm', 'despues')], 'filo', None, (1.0, -1.0, 1.6),
     'El agujero corta el borde y deja dos filos de 29° de material (rojo).'),
    ('pieza_partida', 'Ranura que parte la pieza en dos', c_corte_que_parte,
     [('prof_corte', '10 mm', 'antes'), ('prof_corte', '20 mm', 'despues')], 'partida', None, VISTA,
     'La ranura llega al fondo y el diseño queda en dos cuerpos sueltos (uno en rojo).'),
    ('sin_efecto', 'Operación que no hace nada', c_saliente,
     [('alto', '5 mm', 'antes'), ('alto', '-5 mm', 'despues')], None, None, VISTA,
     'El saliente se extruye hacia dentro: la operación sigue en el historial, sana, y no cambia nada.'),
    ('pared_desaparece', 'Pared 0: las dos cajas se funden', c_pared_entre_cajas,
     [('pared', '2 mm', 'antes'), ('pared', '0 mm', 'despues')], None, None, VISTA,
     'Con pared 0 las dos cajas son una. La geometría es válida; solo se nota comparando.'),
    ('cota_negativa', 'Cota negativa aceptada', c_ancho_de_caja,
     [('ancho', '2 mm', 'antes'), ('ancho', '-2 mm', 'despues')], None, None, VISTA,
     'El parámetro dice -2 mm y la caja sale igual que con +2 mm.'),
    ('redondeo_excesivo', 'Redondeo de 30 mm en una pieza de 40 mm', c_redondeo_exterior,
     [('radio_ext', '3 mm', 'antes'), ('radio_ext', '30 mm', 'despues')], None, None, (0.6, -1.0, 1.8),
     'Un radio mayor que media pieza cambia la forma y borra caras; Fusion recién falla a 45 mm.'),
    ('boceto_espejo', 'El parámetro vuelve a su valor y la pieza no', construir_eje,
     [('ranura_prof', '1.5 mm', 'antes'), ('ranura_prof', '15 mm', None), ('ranura_prof', '1.5 mm', 'despues')],
     'vacio', None, {'direccion': (0.25, 1.0, 0.35), 'objetivo_mm': (28.5, 0, 0), 'ancho_mm': 62,
                     'corte': True},
     'Vista en corte por el eje. Mismo valor del parámetro: el boceto resolvió al otro lado del '
     'eje y la ranura de salida quedó enterrada como un anillo hueco (rojo). El boceto sigue '
     '"totalmente restringido".'),
]


def capturas_silenciosos():
    os.makedirs(CARPETA, exist_ok=True)
    cfg = cfg_desde_args(ARGS)
    solo = ARGS.get('solo')
    casos = [capturar_caso(c, cfg, ARGS.get('conservar'), CARPETA) for c in CASOS if not solo or c[0] == solo]
    resumen = []
    for fila in casos:
        resumen.append('== {clave}: {titulo}'.format(**fila))
        if fila.get('error'):
            resumen.append('   ERROR: ' + fila['error'].strip().splitlines()[-1])
        for e in fila.get('excepciones', []):
            resumen.append('   excepción al cambiar ' + e)
        for img in fila['imagenes']:
            resumen.append('   {:<8} {} | Fusion: {} | rojo: {} ({} caras, {} aristas) | alertas: {}{}'.format(
                img['etiqueta'], img['archivo'], '; '.join(img['fusion']) or 'sano',
                img['resaltado'] or '-', img['caras_rojas'], img['aristas_rojas'], '; '.join(img['alertas']) or '-',
                '' if img['guardada'] else '  NO SE GUARDÓ'))
    return {'resumen': resumen, 'carpeta': CARPETA, 'casos': casos}


result = capturas_silenciosos()
