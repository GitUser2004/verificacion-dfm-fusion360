"""Pone título y datos a las capturas de la demo 11. Se ejecuta FUERA de Fusion.

Lee salidas/11_capturas_silenciosos.json y las imágenes de
capturas/silenciosos/crudas, y escribe en capturas/silenciosos:
  - NN_<clave>.png   una lámina por caso: antes y después, con lo que dice
                     Fusion y lo que miden los indicadores;
  - todas.png        todas las láminas en una sola hoja;
  - README.md        la lista con las imágenes.

Uso, desde la carpeta del proyecto (necesita Pillow):
    python capturas/anotar.py
"""
import json
import os

from PIL import Image, ImageChops, ImageDraw, ImageFont

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, 'salidas', '11_capturas_silenciosos.json')
CARPETA = os.path.join(RAIZ, 'capturas', 'silenciosos')
CRUDAS = os.path.join(CARPETA, 'crudas')

PANEL = 760          # ancho de cada imagen dentro de la lámina
MARGEN = 24
FONDO = (255, 255, 255)
TEXTO = (30, 30, 30)
GRIS = (110, 110, 110)
VERDE = (25, 120, 60)
ROJO = (190, 25, 30)


def fuente(negrita=False, tam=22):
    for nombre in (('segoeuib.ttf', 'arialbd.ttf') if negrita else ('segoeui.ttf', 'arial.ttf')):
        try:
            return ImageFont.truetype(os.path.join('C:/Windows/Fonts', nombre), tam)
        except OSError:
            continue
    return ImageFont.load_default()


def recortar_fondo(imagen):
    """Quita el margen uniforme alrededor de la pieza para aprovechar el panel."""
    fondo = Image.new(imagen.mode, imagen.size, imagen.getpixel((2, 2)))
    caja = ImageChops.difference(imagen, fondo).convert('L').point(lambda v: 255 if v > 18 else 0).getbbox()
    if not caja:
        return imagen
    x0, y0, x1, y1 = caja
    holgura = 30
    return imagen.crop((max(0, x0 - holgura), max(0, y0 - holgura),
                        min(imagen.width, x1 + holgura), min(imagen.height, y1 + holgura)))


def ajustar(imagen, ancho, alto):
    imagen = recortar_fondo(imagen.convert('RGB'))
    escala = min(ancho / imagen.width, alto / imagen.height)
    imagen = imagen.resize((max(1, int(imagen.width * escala)), max(1, int(imagen.height * escala))),
                           Image.LANCZOS)
    lienzo = Image.new('RGB', (ancho, alto), imagen.getpixel((1, 1)))
    lienzo.paste(imagen, ((ancho - imagen.width) // 2, (alto - imagen.height) // 2))
    return lienzo


def lineas_de_panel(caso, img):
    """(texto, color, negrita) que van debajo de cada imagen."""
    etiqueta = 'ANTES' if img['etiqueta'] == 'antes' else 'DESPUÉS'
    valor = img['parametros'].get(caso['parametro'], '?')
    salida = [('{}   {} = {}'.format(etiqueta, caso['parametro'], valor), TEXTO, True)]
    if img['fusion']:
        salida.append(('Fusion avisa: ' + img['fusion'][0][:58] + '…', ROJO, False))
    else:
        salida.append(('Fusion: {} operaciones, todas sanas'.format(img['operaciones']), VERDE, False))
    medido = img['resaltado'] or (', '.join(img['alertas']) if img['alertas'] else '')
    if medido:
        salida.append(('Medido: ' + medido, ROJO, False))
    else:
        salida.append(('Medido: sin alertas geométricas', GRIS, False))
    h = img['huella']
    salida.append(('{} cuerpo(s), {} caras, {:,.0f} mm³'.format(h[0], h[1], h[2]).replace(',', ' '), GRIS, False))
    return salida


def partir(texto, fuente_, ancho, dibujo):
    """Parte el texto en líneas que caben en 'ancho' píxeles."""
    lineas, actual = [], ''
    for palabra in texto.split():
        prueba = (actual + ' ' + palabra).strip()
        if dibujo.textlength(prueba, font=fuente_) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    return lineas + ([actual] if actual else [])


def lamina(numero, caso, crudas=CRUDAS):
    imagenes = [i for i in caso['imagenes'] if i['guardada']]
    alto_img = int(PANEL * 2 / 3)
    f_titulo, f_texto, f_neg = fuente(True, 34), fuente(False, 22), fuente(True, 22)
    ancho = MARGEN + 2 * (PANEL + MARGEN)   # todas las láminas del mismo ancho
    medidor = ImageDraw.Draw(Image.new('RGB', (1, 1)))
    explicacion = partir(caso['explicacion'], f_texto, ancho - 2 * MARGEN, medidor)
    alto = 80 + alto_img + 4 * 32 + 30 + 30 * len(explicacion) + 20
    hoja = Image.new('RGB', (ancho, alto), FONDO)
    dibujo = ImageDraw.Draw(hoja)
    titulo = '{}. {}'.format(numero, caso['titulo']) if numero else caso['titulo']
    dibujo.text((MARGEN, 22), titulo, font=f_titulo, fill=TEXTO)
    for k, img in enumerate(imagenes):
        # Con una sola imagen, va centrada.
        x = MARGEN + k * (PANEL + MARGEN) if len(imagenes) > 1 else (ancho - PANEL) // 2
        hoja.paste(ajustar(Image.open(os.path.join(crudas, img['archivo'])), PANEL, alto_img), (x, 80))
        dibujo.rectangle((x, 80, x + PANEL - 1, 80 + alto_img - 1), outline=(210, 210, 210))
        y = 80 + alto_img + 10
        for texto, color, negrita in lineas_de_panel(caso, img):
            dibujo.text((x, y), texto, font=f_neg if negrita else f_texto, fill=color)
            y += 32
    y = 80 + alto_img + 4 * 32 + 30
    for linea in explicacion:
        dibujo.text((MARGEN, y), linea, font=f_texto, fill=TEXTO)
        y += 30
    return hoja


def hoja_resumen(laminas):
    """Todas las láminas, reducidas, en dos columnas."""
    ancho_col = 900
    reducidas = [l.resize((ancho_col, int(l.height * ancho_col / l.width)), Image.LANCZOS) for l in laminas]
    filas = [reducidas[i:i + 2] for i in range(0, len(reducidas), 2)]
    alto = sum(max(r.height for r in fila) + 20 for fila in filas) + 20
    hoja = Image.new('RGB', (2 * ancho_col + 60, alto), (240, 240, 240))
    y = 20
    for fila in filas:
        for k, r in enumerate(fila):
            hoja.paste(r, (20 + k * (ancho_col + 20), y))
        y += max(r.height for r in fila) + 20
    return hoja


def main():
    with open(DATOS, encoding='utf-8') as f:
        casos = json.load(f)['result']['casos']
    laminas, indice = [], ['# Errores silenciosos: capturas', '',
                           'Generadas con `demos/11_capturas_silenciosos.py` y rotuladas con '
                           '`capturas/anotar.py`. En rojo, las caras del defecto; las líneas de espesor cero van marcadas con un tubo rojo. "Fusion" es lo que '
                           'reporta el historial; "Medido" es lo que calculan los indicadores propios.', '']
    for numero, caso in enumerate(casos, 1):
        if caso.get('error') or not caso['imagenes']:
            print('sin imágenes:', caso['clave'])
            continue
        hoja = lamina(numero, caso)
        nombre = '{:02d}_{}.png'.format(numero, caso['clave'])
        hoja.save(os.path.join(CARPETA, nombre))
        laminas.append(hoja)
        indice += ['## {}. {}'.format(numero, caso['titulo']), '', caso['explicacion'], '',
                   '![{}]({})'.format(caso['titulo'], nombre), '']
        print('lámina', nombre)
    hoja_resumen(laminas).save(os.path.join(CARPETA, 'todas.png'))
    with open(os.path.join(CARPETA, 'README.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(indice))
    print('listo:', len(laminas), 'láminas en', CARPETA)


POR_ERROR = os.path.join(RAIZ, 'capturas', 'por_error')
NOMBRES_PIEZA = {'bloque': 'Bloque de prueba (demo 11)', 'eje': 'Eje torneado',
                 'soporte': 'Soporte fresado', 'impreso': 'Soporte impreso (FDM)'}
ARCHIVO_PIEZA = {'bloque': 'bloque.png', 'eje': 'eje_torneado.png', 'soporte': 'soporte_fresado.png',
                 'impreso': 'soporte_impreso.png'}


def estado(caso):
    """'silencioso', 'avisa' o 'no se reprodujo' según la captura del después."""
    despues = [i for i in caso['imagenes'] if i['etiqueta'] == 'despues']
    if caso.get('error') or not despues:
        return 'no se reprodujo'
    return 'avisa' if despues[-1]['fusion'] else 'silencioso'


def main_por_error():
    """Una carpeta por error (capturas/por_error/NN_clave) con una lámina por pieza:
    la del bloque de la demo 11 y las de las piezas de ejemplo de la demo 13."""
    with open(DATOS, encoding='utf-8') as f:
        bloque = {c['clave']: c for c in json.load(f)['result']['casos']}
    with open(os.path.join(POR_ERROR, 'no_aplica.json'), encoding='utf-8') as f:
        no_aplica = {(n['error'], n['pieza']): n['motivo'] for n in json.load(f)}
    claves = sorted(os.path.splitext(n)[0] for n in os.listdir(CARPETA) if n[:2].isdigit() and n.endswith('.png'))
    tabla = ['# Errores silenciosos por error', '',
             'Cada carpeta junta el mismo error en el bloque de prueba (demo 11) y en las piezas de '
             'ejemplo (demo 13). "Silencioso": Fusion deja todo el historial sano. "Avisa": en esa '
             'pieza Fusion sí marca una advertencia o un error.', '',
             '| Error | Bloque | Eje torneado | Soporte fresado | Soporte impreso |', '|---|---|---|---|---|']
    for carpeta_error in claves:
        numero, clave = int(carpeta_error[:2]), carpeta_error[3:]
        destino = os.path.join(POR_ERROR, carpeta_error)
        crudas = os.path.join(destino, 'crudas')
        os.makedirs(crudas, exist_ok=True)
        caso_bloque = bloque[clave]
        Image.open(os.path.join(CARPETA, carpeta_error + '.png')).save(os.path.join(destino, ARCHIVO_PIEZA['bloque']))
        filas = {'bloque': estado(caso_bloque)}
        texto = ['# {}. {}'.format(numero, caso_bloque['titulo']), '',
                 '## {} ({})'.format(NOMBRES_PIEZA['bloque'], filas['bloque']), '', caso_bloque['explicacion'], '',
                 '![{0}]({1})'.format(NOMBRES_PIEZA['bloque'], ARCHIVO_PIEZA['bloque']), '']
        for pieza in ('eje', 'soporte', 'impreso'):
            ruta = os.path.join(crudas, pieza + '.json')
            if not os.path.exists(ruta):
                motivo = no_aplica.get((carpeta_error, pieza))
                filas[pieza] = 'no aplica' if motivo else '-'
                if motivo:
                    texto += ['## {} (no aplica)'.format(NOMBRES_PIEZA[pieza]), '', 'No se puede producir '
                              'cambiando solo los parámetros de la pieza: ' + motivo + '.', '']
                continue
            with open(ruta, encoding='utf-8') as f:
                caso = json.load(f)
            filas[pieza] = estado(caso)
            if caso.get('error') or not caso['imagenes']:
                texto += ['## {} (no se reprodujo)'.format(NOMBRES_PIEZA[pieza]), '', 'La demo falló al construirla.', '']
                continue
            lamina(None, caso, crudas).save(os.path.join(destino, ARCHIVO_PIEZA[pieza]))
            texto += ['## {} ({})'.format(NOMBRES_PIEZA[pieza], filas[pieza]), '', caso['explicacion'], '',
                      '![{0}]({1})'.format(NOMBRES_PIEZA[pieza], ARCHIVO_PIEZA[pieza]), '']
        with open(os.path.join(destino, 'README.md'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(texto))
        tabla.append('| [{}. {}]({}/README.md) | {} |'.format(
            numero, caso_bloque['titulo'], carpeta_error,
            ' | '.join(filas[p] for p in ('bloque', 'eje', 'soporte', 'impreso'))))
        print(carpeta_error, filas)
    with open(os.path.join(POR_ERROR, 'README.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(tabla) + '\n')


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['por_error']:
        main_por_error()
    else:
        main()
