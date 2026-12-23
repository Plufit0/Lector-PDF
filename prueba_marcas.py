# -*- coding: utf-8 -*-
"""
prueba_marcas.py — marcas al azar, como las de una persona, contra la hoja-guía.

Inventa hojas de decisión (opciones A, B y C, a distinta separación, en lista o en
un renglón, con y sin casillas), les hace encima una marca con una intención
conocida y mira qué dice la guía. La regla: nombra la opción correcta o dice que
no está segura; nunca otra, ni un gesto distinto del que se hizo.

    python prueba_marcas.py [cuantas] [semilla]            porcentajes
    python prueba_marcas.py hojas CARPETA [cuantas]        guías para leer a ciegas
"""

import collections
import itertools
import json
import math
import os
import random
import re
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anotaciones as A
import guia as G

VERBOS = ["Comprar", "Alquilar", "Pintar", "Mover", "Cambiar", "Probar", "Guardar", "Vender",
          "Sacar", "Traer", "Esperar", "Repetir", "Usar", "Dejar", "Ir", "Ver"]
COSAS = ["la mesa", "el tablero", "las cartas", "el portón", "la vereda", "el techo", "un color",
         "la caja", "dos fichas", "el dado", "la puerta", "el mazo", "la bici", "un perro"]
COLAS = ["", "verde", "de madera", "antes del lunes", "sin apuro", "en enero", "para todos",
         "con ayuda de alguien", "y avisar después al resto del grupo"]

# Qué puede afirmar la guía de cada gesto sin decir algo que no se hizo.
VALE = {"circulo": {"circulo"}, "tilde": {"tilde"}, "cruz_casilla": {"cruz_neutra"},
        "cruz_texto": {"cruz", "cruz_neutra"}, "tachado": {"tachado"}, "ida_vuelta": {"tachado"},
        "subrayado": {"subrayado"}, "flecha": {"flecha"}, "nota": {"nota"}}
CLASES = tuple(VALE)


def hoja(azar):
    """Una hoja de decisión: (documento, opciones, casillas). Cada opción es
    (texto, recuadro del texto, recuadro de la casilla o None)."""
    doc = pymupdf.open()
    p = doc.new_page(width=595, height=842)
    letra = azar.choice([9, 10, 11, 12, 13])
    fuente = azar.choice(["helv", "tiro"])
    textos = []
    for k in range(3):
        verbo, cosa = VERBOS[azar.randrange(5) * 3 + k], COSAS[azar.randrange(4) * 3 + k]
        textos.append((verbo + " " + cosa + " " + COLAS[azar.randrange(3) * 3 + k]).strip())
    rotulo = azar.choice(["%s) ", "%s. ", "Opción %s: ", ""])
    textos = [(rotulo % "ABC"[k] if rotulo else "") + s for k, s in enumerate(textos)]
    casilla = azar.choice(["", "", "dibujada", "[ ]", "( )"])
    y = azar.uniform(150, 420)
    x = azar.uniform(60, 130)
    renglon = azar.random() < 0.25
    p.insert_text((x, y - azar.uniform(letra * 2.2, 50)), "¿Qué hacemos con esto?",
                  fontsize=letra + 2, fontname=fuente)
    if renglon:         # las tres seguidas en un renglón: textos cortos
        textos = [s.rsplit(" ", max(0, len(s.split()) - (3 if rotulo.startswith("Op") else 2)))[0]
                  for s in textos]
    opciones, paso = [], letra * azar.uniform(1.25, 4.0)
    hueco = azar.uniform(letra * 1.6, 60)
    for s in textos:
        caja = None
        x0 = x
        if casilla == "dibujada":
            lado = letra * 0.95
            caja = pymupdf.Rect(x0, y - lado * 0.9, x0 + lado, y + lado * 0.1)
            p.draw_rect(caja, width=0.8)
            x0 += lado + letra * 0.6
        elif casilla:
            p.insert_text((x0, y), casilla, fontsize=letra, fontname=fuente)
            ancho = pymupdf.get_text_length(casilla, fuente, letra)
            caja = pymupdf.Rect(x0, y - letra * 0.75, x0 + ancho, y + letra * 0.2)
            x0 += ancho + letra * 0.5
        p.insert_text((x0, y), s, fontsize=letra, fontname=fuente)
        x1 = x0 + pymupdf.Font(fuente).text_length(s, letra)
        # Lo que se ve de las letras: de la altura de las mayúsculas a la línea base.
        opciones.append((s, pymupdf.Rect(x0, y - 0.72 * letra, x1, y), caja))
        if renglon:
            x = x1 + hueco
        else:
            y += paso
    if not renglon:
        p.insert_text((opciones[0][1].x0, y + 20), "Contestar antes del viernes",
                      fontsize=letra, fontname=fuente)
    return doc, opciones, letra, (paso if not renglon else 60.0), renglon


def _mano(azar, pts, temblor=0.5):
    """Con el temblor de una mano y los puntos que deja el mouse."""
    sale, dx, dy = [], 0.0, 0.0
    for x, y in pts:
        dx, dy = 0.7 * dx + azar.gauss(0, temblor * 0.6), 0.7 * dy + azar.gauss(0, temblor * 0.6)
        sale.append((x + dx, y + dy))
    return sale


def _recta(azar, a, b, comba=0.0):
    n = max(4, int(math.dist(a, b) / 4))
    nx, ny = -(b[1] - a[1]), b[0] - a[0]
    largo = math.hypot(nx, ny) or 1
    return _mano(azar, [(a[0] + (b[0] - a[0]) * i / n + nx / largo * comba * math.sin(math.pi * i / n),
                         a[1] + (b[1] - a[1]) * i / n + ny / largo * comba * math.sin(math.pi * i / n))
                        for i in range(n + 1)], 0.35)


def marcar(azar, clase, opcion, letra, paso, renglon):
    """Los trazos (o la nota) de ese gesto sobre esa opción."""
    texto, r, caja = opcion
    aire = min(paso - letra * 0.72, letra) * 0.5     # hasta donde llega sin meterse en otra
    medio = (r.y0 + r.y1) / 2
    lapiz = lambda trazos: [{"tipo": "lapiz", "color": (0.88, 0.19, 0.19), "grosor": 2.0,     # noqa: E731
                             "trazos": [t]} for t in trazos]
    if clase == "circulo":
        que = azar.choice(["todo", "todo", "parte", "rotulo"] + (["casilla"] if caja else []))
        if que == "casilla":
            r = caja
        elif que == "rotulo":
            r = pymupdf.Rect(r.x0, r.y0, r.x0 + pymupdf.get_text_length(texto.split()[0], "helv", letra), r.y1)
        elif que == "parte":
            r = pymupdf.Rect(r.x0, r.y0, r.x0 + r.width * azar.uniform(0.4, 0.8), r.y1)
        if que == "todo" and caja and azar.random() < 0.5:
            r = pymupdf.Rect(caja.x0, r.y0, r.x1, r.y1)
        rx = r.width / 2 + azar.uniform(3, 9)
        ry = r.height / 2 + azar.uniform(0.35, 1.0) * max(2.5, aire)
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2 + azar.uniform(-0.12, 0.12) * ry
        desde = azar.uniform(0, 2 * math.pi)
        vuelta = 2 * math.pi * azar.choice([azar.uniform(0.80, 0.95), azar.uniform(0.95, 1.12), 2.02])
        sentido = azar.choice([-1, 1])
        chato = azar.choice([1.0, 1.0, 0.55])      # óvalo o casi un rectángulo redondeado
        pts = []
        n = max(24, int((rx + ry) * abs(vuelta) / 5))
        for i in range(n + 1):
            a = desde + sentido * vuelta * i / n
            c, s = math.cos(a), math.sin(a)
            pts.append((cx + rx * math.copysign(abs(c) ** chato, c) * (1 + 0.05 * i / n),
                        cy + ry * math.copysign(abs(s) ** chato, s) * (1 + 0.05 * i / n)))
        return lapiz([_mano(azar, pts, 0.7)])
    if clase in ("tilde", "cruz_casilla"):
        if caja:
            cx, cy = (caja.x0 + caja.x1) / 2, (caja.y0 + caja.y1) / 2
        elif renglon or azar.random() < 0.7:
            cx, cy = r.x0 - azar.uniform(6, 11), medio
        else:
            cx, cy = r.x1 + azar.uniform(8, 30), medio
        cx, cy = cx + azar.uniform(-1.5, 1.5), cy + azar.uniform(-1.5, 1.5)
        t = letra * azar.uniform(0.45, 0.8)
        if clase == "cruz_casilla":
            return lapiz([_recta(azar, (cx - t, cy - t), (cx + t, cy + t)),
                          _recta(azar, (cx + t, cy - t * azar.uniform(0.8, 1.2)), (cx - t, cy + t))])
        cola = azar.uniform(1.0, 2.4)
        pts = _recta(azar, (cx - t * 0.7, cy), (cx - t * 0.1, cy + t * 0.8)) \
            + _recta(azar, (cx - t * 0.1, cy + t * 0.8), (cx + t * cola, cy - t * cola))[1:]
        return lapiz([pts])
    if clase == "cruz_texto":
        a = azar.uniform(0.2, 0.9) * aire + 1
        b = r if azar.random() < 0.6 else pymupdf.Rect(r.x0 + r.width * 0.2, r.y0, r.x1 - r.width * 0.1, r.y1)
        return lapiz([_recta(azar, (b.x0, b.y0 - a), (b.x1, b.y1 + a)),
                      _recta(azar, (b.x1, b.y0 - a), (b.x0, b.y1 + a))])
    if clase in ("tachado", "ida_vuelta"):
        y = r.y1 - letra * azar.uniform(0.15, 0.42)
        a, b = (r.x0 - azar.uniform(0, 6), y + azar.uniform(-1, 1)), (r.x1 + azar.uniform(0, 6), y + azar.uniform(-1, 1))
        pts = _recta(azar, a, b, azar.uniform(-1, 1))
        for k in range(azar.choice([1, 1, 2, 3]) if clase == "ida_vuelta" else 0):
            a, b = pts[-1], ((r.x0 if k % 2 == 0 else r.x1) + azar.uniform(-5, 5), y + azar.uniform(-2.2, 2.2))
            pts += _recta(azar, a, b, azar.uniform(-1.5, 1.5))[1:]
        return lapiz([pts])
    if clase == "subrayado":
        y = r.y1 + azar.uniform(0.3, max(1.5, min(5.0, aire)))
        pts = _recta(azar, (r.x0, y), (r.x0 + r.width * azar.uniform(0.6, 1.05), y + azar.uniform(-0.8, 0.8)))
        return lapiz([pts])
    if clase == "flecha":
        if renglon:
            punta = ((r.x0 + r.x1) / 2 + azar.uniform(-0.2, 0.2) * r.width, r.y1 + azar.uniform(3, 8))
            cola = (punta[0] + azar.uniform(-60, 60), punta[1] + azar.uniform(50, 120))
        else:
            punta = (r.x1 + azar.uniform(3, 14), medio + azar.uniform(-1.5, 1.5))
            cola = (punta[0] + azar.uniform(50, 130), punta[1] + azar.uniform(-60, 60))
        ang = math.atan2(cola[1] - punta[1], cola[0] - punta[0])
        cabo = azar.uniform(8, 13)
        a, b = ((punta[0] + cabo * math.cos(ang + s), punta[1] + cabo * math.sin(ang + s))
                for s in (0.55, -0.55))
        cuerpo = _recta(azar, cola, punta, azar.uniform(-4, 4))
        forma = azar.choice([2, 1, 0])
        if forma == 2:
            return lapiz([cuerpo, _recta(azar, a, punta), _recta(azar, punta, b)])
        if forma == 1:
            return lapiz([cuerpo, _recta(azar, a, punta) + _recta(azar, punta, b)[1:]])
        return lapiz([cuerpo + _recta(azar, punta, a)[1:] + _recta(azar, a, punta)[1:]
                      + _recta(azar, punta, b)[1:]])
    # nota: un clic al lado de la opción; el programa la centra en la altura del clic
    alto = A.medir_nota("esta")[1]
    if renglon:
        x, y = (r.x0 + r.x1) / 2 - 20, r.y1 + azar.uniform(4, 10)
    else:
        x, y = r.x1 + azar.uniform(6, 60), medio + azar.uniform(-2, 2) - (alto / 2 if NOTA_CENTRADA else 0)
    return [{"tipo": "texto", "x": x, "y": y, "color": (0.88, 0.19, 0.19), "texto": "esta"}]


NOTA_CENTRADA = True


def que_dice(det, opciones):
    """(gesto que afirma la guía o None si no se juega, opciones que nombra)."""
    plano = re.sub(r"<[^>]+>", "", det)
    # Dónde está el renglón o de dónde sale una flecha no es lo que se eligió.
    plano = re.sub(r'(Justo encima dice|También roza): "[^"]*"\.|sale de cerca de "[^"]*"|'
                   r'; justo encima: "[^"]*"', "", plano)
    gesto = None
    for clave, clase in (("tachado", "tachado"), ("subrayado", "subrayado"), ("tilde de visto", "tilde"),
                         ("apunta a", "flecha"), ("círculo", "circulo"), ("cruz (X)", "cruz"),
                         ("raya vertical", "vertical"), ("Dice:", "nota")):
        if clave in plano:
            gesto = clase
            break
    if gesto == "cruz" and "tachar o que está mal" not in plano:
        gesto = "cruz_neutra"
    if "puede ser un subrayado o un tachado" in plano or "Está dibujado encima" in plano:
        gesto = None
    if gesto == "nota":         # solo lo que dice de su altura (o lo que tapa)
        m = re.search(r'a su misma altura, "(.*?)"; justo debajo', plano)
        cerca = m.group(1) if m else ""
        if cerca in ("(espacio en blanco)", ""):
            cerca = plano
    else:
        cerca = plano
        m = re.search(r'(entre (?:dos renglones, )?"[^"]*".*?): no está claro', plano)
        if m:
            cerca = m.group(1)
        m = re.search(r'junto a "(.*?)"; a su misma altura', plano)
        if m:
            cerca = '"%s"' % m.group(1)
    citas = " / ".join(re.findall(r'"([^"]*)"', cerca)) if gesto != "nota" or '"' in cerca else cerca
    nombra = set()
    for k, (texto, _r, _c) in enumerate(opciones):
        propias = {w for w in texto.split() if not any(
            w in otra[0].split() for j, otra in enumerate(opciones) if j != k)}
        if propias & set(citas.split()):
            nombra.add(k)
    return gesto, nombra


def juzgar(clase, k, dets, opciones):
    """'bien', 'dudosa' (no se juega o nombra varias) o 'mal'."""
    peor = "bien"
    if len(dets) != 1:
        return "mal"
    for det in dets:
        gesto, nombra = que_dice(det, opciones)
        if gesto is not None and gesto not in VALE[clase]:
            return "mal"
        if nombra and k not in nombra:
            return "mal"
        if gesto is None or nombra != {k}:
            peor = "dudosa"
    return peor


def caso(azar, clase=None):
    doc, opciones, letra, paso, renglon = hoja(azar)
    k = azar.randrange(3)
    clase = clase or azar.choice(CLASES)
    marcas = marcar(azar, clase, opciones[k], letra, paso, renglon)
    pagina = doc[0]
    extra = {}
    if hasattr(G, "casillas_de"):
        extra["casillas"] = {0: G.casillas_de(pagina)}
    dets = [e["det"] for e in G.armar({0: marcas}, {0: G.palabras_de(pagina)}, A.rect_marca,
                                      {0: pymupdf.Rect(pagina.rect)}, **extra)]
    return doc, opciones, k, clase, marcas, dets


def caso_varias(azar):
    """Dos o tres opciones marcadas a la vez, cada una con su gesto: cada marca
    tiene que llegar por separado y con la suya."""
    doc, opciones, letra, paso, renglon = hoja(azar)
    cuales = sorted(azar.sample(range(3), azar.choice([2, 3])))
    una = azar.choice([None, "tilde", "cruz_casilla"])
    gestos = [una or azar.choice([c for c in CLASES if c not in ("nota", "flecha")]) for _ in cuales]
    marcas = [marcar(azar, c, opciones[k], letra, paso, renglon) for c, k in zip(gestos, cuales)]
    pagina = doc[0]
    extra = {"casillas": {0: G.casillas_de(pagina)}} if hasattr(G, "casillas_de") else {}
    dets = [e["det"] for e in G.armar({0: sum(marcas, [])}, {0: G.palabras_de(pagina)}, A.rect_marca,
                                      {0: pymupdf.Rect(pagina.rect)}, **extra)]
    doc.close()
    pares, textos = list(zip(gestos, cuales)), [o[0] for o in opciones]
    if len(dets) != len(pares):
        # Un borrón que nombra a todas y no afirma nada no miente, pero no sirve.
        flojo = all(que_dice(d, opciones)[0] is None for d in dets) and \
            set().union(*(que_dice(d, opciones)[1] for d in dets)) >= set(cuales)
        return "dudosa" if flojo else "mal", gestos, cuales, textos, dets
    mejor = "mal"
    for orden in itertools.permutations(pares):
        notas = {juzgar(c, k, [d], opciones) for (c, k), d in zip(orden, dets)}
        if "mal" not in notas:
            mejor = "bien" if notas == {"bien"} else "dudosa"
            if mejor == "bien":
                break
    return mejor, gestos, cuales, textos, dets


def medir_varias(cuantas=300, semilla=1):
    cuenta, malas = collections.Counter(), []
    for n in range(cuantas):
        v = caso_varias(random.Random("varias-%s-%s" % (semilla, n)))
        cuenta[v[0]] += 1
        if v[0] != "bien":
            malas.append(v)
    return {"varias juntas": cuenta}, malas


def medir(cuantas=900, semilla=1, ejemplos=0):
    """{gesto: Counter(bien, dudosa, mal)}, repartidas parejo entre los gestos."""
    cuenta = {c: collections.Counter() for c in CLASES}
    malas = []
    for n in range(cuantas):
        azar = random.Random("%s-%s" % (semilla, n))
        clase = CLASES[n % len(CLASES)]
        doc, opciones, k, clase, marcas, dets = caso(azar, clase)
        v = juzgar(clase, k, dets, opciones)
        cuenta[clase][v] += 1
        if v != "bien" and len(malas) < 4000:
            malas.append((v, clase, n, [o[0] for o in opciones], "ABC"[k], dets))
        doc.close()
    return cuenta, malas


def tabla(cuenta):
    total = sum(cuenta.values(), collections.Counter())
    for nombre, c in list(cuenta.items()) + [("TOTAL", total)]:
        n = sum(c.values()) or 1
        print("  %-13s bien %5.1f %%   dudosa %5.1f %%   MAL %5.1f %%   (%d)" % (
            nombre, 100 * c["bien"] / n, 100 * c["dudosa"] / n, 100 * c["mal"] / n, n))
    return total


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["hojas"]:
        carpeta, cuantas = args[1], int(args[2]) if len(args) > 2 else 45
        os.makedirs(carpeta, exist_ok=True)
        clave, texto = [], []
        for n in range(cuantas):
            clase = CLASES[n % len(CLASES)]
            doc, opciones, k, clase, marcas, dets = caso(random.Random("ciega-%d" % n), clase)
            texto.append("### HOJA %d\nTexto del documento:\n%s\nGuía:\n%s\n" % (
                n + 1, "\n".join("  " + r[2] for r in G._renglones(G.palabras_de(doc[0]))),
                "\n".join("  Marca %d: %s" % (i, re.sub(r"<[^>]+>", "", d)) for i, d in enumerate(dets, 1))))
            clave.append({"hoja": n + 1, "opcion": "ABC"[k], "gesto": clase, "opciones": [o[0] for o in opciones]})
        with open(os.path.join(carpeta, "guias.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(texto))
        with open(os.path.join(carpeta, "clave.json"), "w", encoding="utf-8") as f:
            json.dump(clave, f, ensure_ascii=False, indent=1)
        sys.exit()
    cuenta, malas = medir(int(args[0]) if args else 900, args[1] if len(args) > 1 else 1)
    tabla(cuenta)
    varias, malas2 = medir_varias(int(args[0]) // 3 if args else 300, args[1] if len(args) > 1 else 1)
    tabla(varias)
    malas += malas2
    for m in malas[:int(args[2]) if len(args) > 2 else 0]:
        print(m)
