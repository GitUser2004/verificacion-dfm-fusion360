"""Extractor: lee la pieza abierta en Fusion y arma el contexto del motor.

Solo mide; no compara con umbrales (eso es del motor). Usa las mediciones de
demos/comun.py, que se pasa como argumento 'c': así este archivo no importa
Fusion y se puede probar fuera con un doble.

Límites: un solo eje de herramienta, el primer cuerpo sólido, las cavidades salen de
las extrusiones de corte del historial, la altura de pared solo se mide entre caras
planas y las roscas solo en el componente raíz.
"""
VUELTA_COMPLETA = 0.95   # fracción de cilindro desde la que es un agujero y no un redondeo
PARED_INTERES_MM = 2.0   # hasta qué espesor se buscan paredes; los umbrales de pared no pueden pasarlo


def extraer(diseno, c, eje=(0, 0, 1)):
    solidos = [b for b in diseno.rootComponent.bRepBodies if b.isSolid]
    ctx = {'radios_internos': [], 'agujeros': [], 'cavidades': [], 'no_medido': [],
           'pieza_mm': None, 'paredes': [], 'paredes_altas': [], 'roscas': [],
           'topologia': {
               'cuerpos': len(solidos),
               'sin_unir': len(solidos) > 1 and c.falta_unir(diseno, solidos),
               'vacio': not solidos and not any(b.isSolid for k in diseno.allComponents for b in k.bRepBodies),
               'vacios': sum(1 for b in solidos for s in b.shells if s.isVoid),
               # la punta de un cono es una arista degenerada legítima
               'no_variedad': sum(1 for b in solidos for a in b.edges
                                  if not a.isDegenerate and a.coEdges.count != 2)}}
    if not solidos:
        return ctx
    cuerpo, arriba = solidos[0], c.vector_unitario(eje)
    _esquinas_vivas(ctx, diseno, cuerpo, arriba, c)
    _cilindros(ctx, cuerpo, arriba, c)
    _cavidades(ctx, diseno, cuerpo, arriba, c)
    _aparte(ctx, 'Tamaño de la pieza',
            lambda: ctx.update(pieza_mm=[c.mm(e) for e in c.extension_caja(cuerpo.boundingBox)]))
    _aparte(ctx, 'Espesor de pared', lambda: _pared(ctx, cuerpo, c))
    _aparte(ctx, 'Altura de pared', lambda: ctx['paredes_altas'].extend(c.paredes_verticales(cuerpo, arriba)))
    _aparte(ctx, 'Roscas', lambda: _roscas(ctx, diseno, arriba, c))
    return ctx


def _aparte(ctx, que, medir):
    """Una medida que falla se anota y no deja sin revisar lo demás."""
    try:
        medir()
    except Exception as e:
        ctx['no_medido'].append({'operacion': que, 'motivo': (str(e).splitlines() or [repr(e)])[0]})


def _pared(ctx, cuerpo, c):
    s = c.separacion_minima(cuerpo, PARED_INTERES_MM / 10)['por_tipo'].get('pared')
    if s:
        ctx['paredes'].append({'espesor_mm': s['valor_mm'], 'caras': s['caras'], 'donde': s['ubicacion_mm']})


def _roscas(ctx, diseno, arriba, c):
    for fila in c.roscas(diseno, arriba):
        if fila.get('nota'):
            ctx['no_medido'].append({'operacion': fila['operacion'], 'motivo': fila['nota']})
        else:
            ctx['roscas'].append(fila)


def _esquinas_vivas(ctx, diseno, cuerpo, arriba, c):
    largo = {a.tempId: a.length for a in cuerpo.concaveEdges}
    vivas, _ = c.revisar_esquinas_vivas(cuerpo, arriba, {'radio_herr_mm': 0})   # devuelve todas
    terminadas, fallo = c.caras_de_terminacion(diseno) if vivas else (set(), False)
    for v in vivas:
        # Entre caras de un corte, quizá falta el redondeo. Si las hizo un redondeo, no cupo (error silencioso 15).
        ctx['radios_internos'].append({'radio_mm': 0.0, 'profundidad_mm': c.mm(largo[v['arista']]),
                                       'caras': v['caras'], 'donde': v['ubicacion_mm'],
                                       'sin_redondear': not fallo and terminadas.isdisjoint(v['caras'])})


def _cilindros(ctx, cuerpo, arriba, c):
    grupos = {}   # un cilindro puede venir partido en varias caras: mismo eje y radio
    for cara in cuerpo.faces:
        i = c.info_cilindro(cara, arriba)
        if i and i['concava'] and i['paralelo_a_herramienta']:
            grupos.setdefault((i['centro'], round(i['radio'], 5)), []).append((cara, i))
    for (_, radio), miembros in grupos.items():
        fila = {'profundidad_mm': c.mm(max(i['altura'] for _, i in miembros)),
                'caras': [f.tempId for f, _ in miembros], 'donde': c.punto_mm(miembros[0][0].pointOnFace)}
        if sum(i['fraccion'] or 0 for _, i in miembros) >= VUELTA_COMPLETA:
            ctx['agujeros'].append(dict(fila, diametro_mm=c.mm(2 * radio)))
        else:
            ctx['radios_internos'].append(dict(fila, radio_mm=c.mm(radio)))


def _centro(caras, c):
    """Centro de la caja que envuelve las caras, en mm. No depende de su orden, que Fusion cambia al
    recalcular: con un punto de la primera cara, la misma cavidad saltaba 50 mm y parecía otra."""
    if not caras:
        return None
    return [c.mm((min(getattr(f.boundingBox.minPoint, e) for f in caras)
                  + max(getattr(f.boundingBox.maxPoint, e) for f in caras)) / 2) for e in 'xyz']


def _cavidades(ctx, diseno, cuerpo, arriba, c):
    cara = {f.tempId: f for f in cuerpo.faces}
    de_agujero = {i for a in ctx['agujeros'] for i in a['caras']}
    _, datos = c.revisar_cavidades_por_operacion(diseno, arriba, {'relacion_max': float('inf')}, cuerpo)
    for fila in datos['cavidades']:
        if fila.get('nota') or not fila.get('ancho_mm'):
            ctx['no_medido'].append({'operacion': fila['operacion'], 'motivo': fila.get('nota') or 'ancho cero'})
        elif not de_agujero.issuperset(fila['caras']):   # un taladro hecho con extrusión ya está en agujeros
            ctx['cavidades'].append({'operacion': fila['operacion'], 'profundidad_mm': fila['profundidad_mm'],
                                     'ancho_mm': fila['ancho_mm'], 'caras': fila['caras'],
                                     'donde': _centro([cara[i] for i in fila['caras'] if i in cara], c)})
