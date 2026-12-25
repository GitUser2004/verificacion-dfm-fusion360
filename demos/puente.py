"""Cliente del add-in ClaudeBridge: ejecuta una demo dentro de Fusion 360.

Requisito: Fusion abierto y el add-in ClaudeBridge en ejecución
(Shift+S > Add-Ins > ClaudeBridge > Run).

Uso (desde la carpeta del proyecto):
    python demos/puente.py --estado
    python demos/puente.py 03_historial_salud.py
    python demos/puente.py 05_mediciones_fresado.py radio_herr_mm=3 "eje=[0,0,1]"

Los pares clave=valor llegan a la demo en el diccionario ARGS (el valor se
interpreta como JSON si se puede; si no, queda como texto).
El resultado completo se guarda en salidas/<demo>.json (con salida=<nombre>,
en salidas/<nombre>.json) y aquí solo se imprime el resumen.
"""
import json
import os
import sys
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
PUENTE = os.path.join(os.path.expanduser('~'), 'Documents', 'ClaudeBridge')
SALIDAS = os.path.join(os.path.dirname(AQUI), 'salidas')

CARGADOR = '''import os
DEMOS_DIR = {demos!r}
ARGS = {args!r}
for _archivo in ("comun.py", "procesos.py", "perfil.py", "piezas.py", "vistas.py", {demo!r}):
    _ruta = os.path.join(DEMOS_DIR, _archivo)
    with open(_ruta, encoding="utf-8") as _f:
        exec(compile(_f.read(), _ruta, "exec"), globals())
'''


def puente_activo():
    try:
        with open(os.path.join(PUENTE, 'status.json'), encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {'running': False}


def interpretar(valor):
    try:
        return json.loads(valor)
    except ValueError:
        return valor


def ejecutar(demo, args, espera=420):
    if not os.path.exists(os.path.join(AQUI, demo)):
        raise SystemExit('No existe demos/{}'.format(demo))
    if not puente_activo().get('running'):
        raise SystemExit('ClaudeBridge no está en ejecución. Abre Fusion y arranca el add-in.')

    trabajo = time.strftime('%Y%m%d_%H%M%S_') + uuid.uuid4().hex[:6]
    entrada = os.path.join(PUENTE, 'inbox', trabajo + '.py')
    salida = os.path.join(PUENTE, 'outbox', trabajo + '.json')
    temporal = entrada + '.tmp'  # el puente solo mira *.py: se renombra al final
    with open(temporal, 'w', encoding='utf-8') as f:
        f.write(CARGADOR.format(demos=AQUI, args=args, demo=demo))
    os.replace(temporal, entrada)

    limite = time.time() + espera
    while not os.path.exists(salida):
        if time.time() > limite:
            raise SystemExit('Sin respuesta de Fusion tras {} s (¿hay un diálogo abierto?).'.format(espera))
        time.sleep(0.2)
    time.sleep(0.1)
    with open(salida, encoding='utf-8') as f:
        return json.load(f)


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    if argv[0] == '--estado':
        print(json.dumps(puente_activo(), indent=2))
        return 0

    demo = argv[0] if argv[0].endswith('.py') else argv[0] + '.py'
    args = {}
    for par in argv[1:]:
        clave, _, valor = par.partition('=')
        args[clave] = interpretar(valor)

    destino = os.path.join(SALIDAS, '{}.json'.format(args.pop('salida', demo[:-3])))
    respuesta = ejecutar(demo, args)
    os.makedirs(SALIDAS, exist_ok=True)
    with open(destino, 'w', encoding='utf-8') as f:
        json.dump(respuesta, f, indent=2, ensure_ascii=False)

    print('{}  ok={}  {} ms'.format(demo, respuesta.get('ok'), respuesta.get('elapsed_ms')))
    if respuesta.get('stdout'):
        print(respuesta['stdout'].rstrip())
    if not respuesta.get('ok'):
        print(respuesta.get('error'))
        return 1
    resultado = respuesta.get('result')
    if isinstance(resultado, dict) and isinstance(resultado.get('resumen'), list):
        for linea in resultado['resumen']:
            print(linea)
    print('-> ' + destino)
    return 0


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
