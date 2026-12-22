# -*- coding: utf-8 -*-
"""
guia.py — la hoja-guía que hace que una devolución se explique sola.

Lo usa anotaciones.guardar(): al guardar, el programa agrega al principio del
PDF una hoja en TEXTO real que dice qué es el archivo y describe cada marca
(qué es y sobre qué texto del documento cae), y pone junto a cada marca un
círculo violeta con su número.

DECISIONES DE DISENO:

1. Por qué existe (prueba con Gemini, sept-2026): una IA de chat recibió la
   devolución, vio las notas y los dibujos, pero no supo qué palabra estaba
   tachada ni que "Este color no me gusta" estaba atada a "Negro". Esa
   información la calculaba leer_devolucion.py, que solo corre en la PC. Ahora
   viaja DENTRO del PDF: cualquier IA (o persona) la lee sin programas, sin
   copiar ningún texto aparte y sin pasar por otra IA.

2. Todo sale de cuentas con las posiciones (qué palabras hay debajo de cada
   marca): NO se usa ninguna IA, no cuesta nada y funciona sin internet.

3. La hoja-guía va PRIMERO: quien lee (persona o IA) entiende qué es el archivo
   antes de ver el documento. Se reconoce por la clave /LectorGuia de la
   página, y los números y líneas por su nombre (/NM) con PREFIJO. Al reabrir,
   el programa los quita (anotaciones.quitar_guia / cargar) y se regeneran al
   guardar: la guía siempre coincide con las marcas.

4. El idioma de la guía es el de la interfaz, como el sufijo -devolucion /
   -feedback. Los textos viven acá (no en idiomas.py) porque son contenido del
   archivo, no de la interfaz.
"""

import io
import re

import pymupdf

import idiomas
import ocr

CLAVE_PAGINA = "LectorGuia"     # clave propia en el diccionario de la hoja-guía
PREFIJO = "guia-"               # /NM de los números y líneas: no son marcas
VIOLETA = (0.45, 0.18, 0.78)
ZW = "​"                   # espacio de ancho cero (lo traen los PDF de Google Docs)

TEXTOS = {
    "titulo": {"es": "Guía de lectura de esta devolución",
               "en": "How to read this feedback file"},
    "agregada": {"es": "Esta hoja la agregó el programa Lector PDF al guardar. No es parte del documento original.",
                 "en": "This page was added by Lector PDF when saving. It is not part of the original document."},
    "intro": {
        "es": "<b>Para la IA o persona que recibe este archivo:</b> alguien leyó el documento que sigue "
              "(desde la hoja %d de este PDF) y lo marcó encima con dibujos, notas y resaltados. "
              "Las marcas <b>no son "
              "parte del documento original</b>: son lo que esa persona comenta o contesta.",
        "en": "<b>For the AI or person receiving this file:</b> someone read the document that follows "
              "(from page %d of this PDF) and marked it up with drawings, notes and highlights. "
              "The marks <b>are not "
              "part of the original document</b>: they are that person's comments or answers."},
    "como": {
        "es": "Cada marca tiene al lado un <b>círculo violeta con un número</b>. Abajo está qué es cada una "
              "y sobre qué texto del documento cae, calculado por el programa a partir de la posición exacta "
              "de la marca. Usá esta lista para saber a qué texto se refiere cada marca, y la imagen de la "
              "hoja para ver la forma de los dibujos. El texto de las notas también aparece escrito dentro "
              "de las hojas: ese texto es de la persona, no del documento.",
        "en": "Each mark has a <b>purple circle with a number</b> next to it. Below is what each one is and "
              "which text of the document it falls on, computed by the program from the exact position of "
              "the mark. Use this list to know what text each mark refers to, and the image of the page to "
              "see the shape of the drawings. The text of the notes also appears written inside the pages: "
              "that text is the person's, not the document's."},
    "n_marcas": {"es": "Las %d marcas", "en": "The %d marks"},
    "una_marca": {"es": "La marca", "en": "The mark"},
    "marca": {"es": "Marca %d", "en": "Mark %d"},
    "hoja": {"es": "hoja %d del PDF (página %d del documento)",
             "en": "page %d of this PDF (page %d of the document)"},
    "dibujo": {"es": "<b>dibujo a mano</b>, %s, %d trazo%s.",
               "en": "<b>freehand drawing</b>, %s, %d stroke%s."},
    "raya": {"es": 'Es una raya casi horizontal que cruza %s: <b>"%s"</b>.',
             "en": 'It is a nearly horizontal line that crosses %s: <b>"%s"</b>.'},
    "medio": {"es": "por el medio (parece un tachado)", "en": "through the middle (looks like a strikethrough)"},
    "debajo": {"es": "por debajo (parece un subrayado)", "en": "underneath (looks like an underline)"},
    "arriba": {"es": "por arriba", "en": "above"},
    "circulo": {"es": 'Es un círculo (una línea que se cierra) que <b>encierra</b>: <b>"%s"</b>.',
                "en": 'It is a circle (a closed line) that <b>encloses</b>: <b>"%s"</b>.'},
    "circulo_vacio": {"es": "Es un círculo (una línea que se cierra) sin texto adentro. "
                            "La forma se ve en la hoja.",
                      "en": "It is a circle (a closed line) with no text inside. "
                            "The shape can be seen on the page."},
    "flecha": {"es": 'Parece una <b>flecha</b>: sale %s y <b>apunta a</b> <b>"%s"</b>.',
               "en": 'It looks like an <b>arrow</b>: it starts %s and <b>points at</b> <b>"%s"</b>.'},
    "de_la_nota": {"es": 'de la nota "%s"', "en": 'from the note "%s"'},
    "de_cerca": {"es": 'de cerca de "%s"', "en": 'near "%s"'},
    "vertical": {"es": 'Es una raya vertical al costado de estos renglones (los marca): "%s".',
                 "en": 'It is a vertical line beside these lines of text (it marks them): "%s".'},
    "tilde": {"es": 'Parece una <b>tilde de visto</b> (✓) junto a <b>"%s"</b>.',
              "en": 'It looks like a <b>check mark</b> (✓) next to <b>"%s"</b>.'},
    "resaltado": {"es": "<b>resaltado</b> %s.", "en": "<b>highlight</b>, %s."},
    "resaltado_det": {"es": 'La persona resaltó este texto del documento: <b>"%s"</b>.',
                      "en": 'The person highlighted this text of the document: <b>"%s"</b>.'},
    "amarillo": {"es": "amarillo", "en": "yellow"},
    "encima_de": {"es": 'Está dibujado encima de este texto: "%s". La forma se ve en la hoja.',
                  "en": 'It is drawn over this text: "%s". The shape can be seen on the page.'},
    "en_blanco": {"es": 'Está en un espacio en blanco, sin texto debajo. Texto justo encima: "%s"%s. '
                        'La forma del dibujo se ve en la hoja.',
                  "en": 'It is in a blank space, with no text under it. Text right above: "%s"%s. '
                        'The shape of the drawing can be seen on the page.'},
    "y_debajo": {"es": '; justo debajo: "%s"', "en": '; right below: "%s"'},
    "atado_dibujo": {"es": ' La persona lo ató a estas palabras: <b>"%s"</b>.',
                     "en": ' The person tied it to these words: <b>"%s"</b>.'},
    "nota_atada": {"es": "<b>nota atada a una frase</b>.", "en": "<b>note tied to a phrase</b>."},
    "nota_atada_det": {
        "es": 'La persona eligió estas palabras del documento: <b>"%s"</b> y sobre ellas escribió: '
              '<b>"%s"</b>. En la hoja, una línea punteada violeta une la nota con esas palabras.',
        "en": 'The person chose these words of the document: <b>"%s"</b> and wrote about them: '
              '<b>"%s"</b>. On the page, a dotted purple line joins the note to those words.'},
    "nota_suelta": {"es": "<b>nota suelta</b> (no atada a una frase).",
                    "en": "<b>loose note</b> (not tied to a phrase)."},
    "dice": {"es": 'Dice: <b>"%s"</b>. ', "en": 'It says: <b>"%s"</b>. '},
    "tapa": {"es": 'La nota está pegada encima del documento y <b>tapa este texto</b>: "%s". ',
             "en": 'The note sits on top of the document and <b>covers this text</b>: "%s". '},
    "ubicacion": {"es": 'Ubicación: justo encima, "%s"; a su misma altura, "%s"; justo debajo, "%s".',
                  "en": 'Location: right above, "%s"; at the same height, "%s"; right below, "%s".'},
    "cruz": {"es": 'Es una <b>cruz (X)</b> hecha sobre <b>"%s"</b> (suele querer decir tachar o que está mal).',
             "en": 'It is a <b>cross (X)</b> drawn over <b>"%s"</b> (usually means strike out or wrong).'},
    "linea": {"es": "Es una línea recta que va de %s a %s (puede ser una flecha o una unión).",
              "en": "It is a straight line going from %s to %s (it may be an arrow or a connector)."},
    "junto_a": {"es": 'cerca de "%s"', "en": 'near "%s"'},
    "sin_texto": {"es": "un lugar sin texto (%s de la hoja)", "en": "a spot with no text (%s of the page)"},
    "zona": {"es": " En la hoja está %s.", "en": " On the page it is %s."},
    "se_refiere": {"es": " La persona indicó que esta marca <b>se refiere a la marca %d</b>.",
                   "en": " The person stated that this mark <b>refers to mark %d</b>."},
    "sale_flecha": {"es": " De esta nota sale la flecha de la marca %d.",
                    "en": " The arrow of mark %d starts at this note."},
    "al_lado": {"es": " Está pegada a la marca %d (probablemente la explica).",
                "en": " It sits right next to mark %d (it probably explains it)."},
    "nada": {"es": "(nada)", "en": "(nothing)"},
    "blanco": {"es": "(espacio en blanco)", "en": "(blank space)"},
    "rojo": {"es": "rojo", "en": "red"}, "naranja": {"es": "naranja", "en": "orange"},
    "verde": {"es": "verde", "en": "green"}, "azul": {"es": "azul", "en": "blue"},
    "negro": {"es": "negro", "en": "black"},
}


def _t(clave):
    return TEXTOS[clave].get(idiomas.idioma_actual(), TEXTOS[clave]["es"])


def _limpio(s):
    return " ".join((s or "").replace(ZW, " ").split())


def _corto(s, tope=350):
    """Cita larga recortada avisando (un párrafo entero no hace falta entero)."""
    s = s or ""
    return s if len(s) <= tope else s[:s.rfind(" ", 0, tope) if " " in s[:tope] else tope] + " […]"


def _esc(s):
    """Texto del usuario o del documento, seguro dentro del HTML de la guía."""
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _nombre_color(c):
    refs = [("rojo", (0.88, 0.19, 0.19)), ("naranja", (0.96, 0.41, 0.03)),
            ("amarillo", (1.0, 0.86, 0.12)),
            ("verde", (0.18, 0.62, 0.27)), ("azul", (0.10, 0.44, 0.76)),
            ("negro", (0.13, 0.15, 0.16))]
    mejor = min(refs, key=lambda r: sum((a - b) ** 2 for a, b in zip(c[:3], r[1])))
    return _t(mejor[0])


# ------------------------------------------------------ texto de la página ----

def palabras_de(pagina):
    """Palabras de la hoja (sin las marcas propias) con su recuadro.
    Si la hoja es un escaneo, salen del OCR (ver ocr.py)."""
    salida = []
    leidas = ocr.palabras(pagina)
    if leidas and ocr.de_imagen(pagina, leidas):
        leidas = ocr.sin_basura(leidas)
    for w in leidas:
        t = _limpio(w[4])
        if t:
            salida.append((pymupdf.Rect(w[:4]), t))
    return salida


def _filas(palabras):
    filas = {}
    for wr, t in palabras:
        filas.setdefault(round(wr.y0 / 4.0), []).append((wr, t))
    for ws in filas.values():
        ws.sort(key=lambda p: p[0].x0)
    return list(filas.values())


def _canaletas(palabras):
    """Las x donde la hoja esta partida en columnas. Sin esto, la guia citaba
    como un solo renglon la mitad izquierda y la derecha de un texto a dos
    columnas. Una canaleta es un hueco vertical que casi ningun renglon cruza, con
    frases largas a los dos lados (en una tabla las celdas son cortas y el renglon
    entero es lo que se quiere citar)."""
    filas = _filas(palabras)
    if len(filas) < 6:
        return []
    ocupado = {}
    for f in filas:
        xs = set()
        for wr, _t in f:
            xs.update(range(int(wr.x0), int(wr.x1) + 1))
        for x in xs:
            ocupado[x] = ocupado.get(x, 0) + 1
    huecos, desde = [], None
    for x in range(min(ocupado), max(ocupado) + 1):
        libre = ocupado.get(x, 0) <= 0.08 * len(filas)
        if libre and desde is None:
            desde = x
        elif not libre and desde is not None:
            if x - desde >= 8:
                huecos.append((desde + x) / 2.0)
            desde = None
    salida = []
    for g in huecos:
        lados = [(sum(1 for wr, _ in f if wr.x1 <= g), sum(1 for wr, _ in f if wr.x0 >= g))
                 for f in filas]
        dos = [(i, d) for i, d in lados if i and d]
        if (len(dos) >= 5 and sorted(i for i, _ in dos)[len(dos) // 2] >= 4
                and sorted(d for _, d in dos)[len(dos) // 2] >= 4):
            salida.append(g)
    return salida


def _columna(wr, canaletas):
    return sum(1 for g in canaletas if (wr.x0 + wr.x1) / 2 > g)


def _renglones(palabras, canaletas=()):
    """[(y0, y1, texto, x0, x1)] de arriba a abajo, sin mezclar columnas."""
    salida = []
    for ws in _filas(palabras):
        tramos = [[ws[0]]]
        for antes, w in zip(ws, ws[1:]):
            # Se parte solo si el renglon de verdad no pisa la canaleta: un
            # titulo que cruza las dos columnas queda entero.
            if any(antes[0].x1 <= g <= w[0].x0 for g in canaletas):
                tramos.append([])
            tramos[-1].append(w)
        for tr in tramos:
            salida.append((min(w[0].y0 for w in tr), max(w[0].y1 for w in tr),
                           " ".join(t for _, t in tr), tr[0][0].x0, max(w[0].x1 for w in tr)))
    salida.sort()
    return salida


def _juntar(ws, canaletas=()):
    """Palabras en orden de lectura; " / " marca el salto de renglón para no
    inventar una frase seguida que en el documento no existe."""
    ws = sorted(ws, key=lambda p: (_columna(p[0], canaletas), round(p[0].y0 / 4), p[0].x0))
    partes, antes = [], None
    for wr, t in ws:
        if antes is not None and abs(wr.y0 - antes) >= 4:
            partes.append("/")
        partes.append(t)
        antes = wr.y0
    return " ".join(partes)


def _vecinos(renglones, rect):
    """Renglón justo encima, a la misma altura y justo debajo (de su columna)."""
    de_su_lado = [r for r in renglones if r[3] < rect.x1 and r[4] > rect.x0]
    if de_su_lado:
        renglones = [r for r in renglones if r in de_su_lado or (r[1] > rect.y0 + 1
                                                                and r[0] < rect.y1 - 1)]
    arriba = [r for r in renglones if r[1] <= rect.y0 + 1]
    abajo = [r for r in renglones if r[0] >= rect.y1 - 1]
    altura = [r for r in renglones if r[1] > rect.y0 + 1 and r[0] < rect.y1 - 1]
    return (arriba[-1][2] if arriba else "",
            " / ".join(r[2] for r in altura),
            abajo[0][2] if abajo else "")


def _comun(a, b):
    """Superficie que comparten dos recuadros. A mano y no con (a & b): se
    pregunta por cada palabra de la hoja para cada marca, y con los objetos de
    PyMuPDF guardar una hoja muy marcada tardaba varias veces más."""
    ancho = min(a.x1, b.x1) - max(a.x0, b.x0)
    alto = min(a.y1, b.y1) - max(a.y0, b.y0)
    return ancho * alto if ancho > 0 and alto > 0 else 0.0


def _debajo(palabras, rect, fraccion, canaletas=()):
    return _juntar([(wr, t) for wr, t in palabras
                    if _comun(wr, rect) > fraccion * wr.width * wr.height], canaletas)


def _plano(trazo):
    """True si el trazo es una raya acostada (un tachado o un subrayado)."""
    xs, ys = [p[0] for p in trazo], [p[1] for p in trazo]
    ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
    return ancho >= 2 * alto and alto <= max(9.0, 0.12 * ancho)


def _agrupar_dibujos(dibujos):
    """Trazos que se tocan (12 pt de margen) son UN dibujo: una cara hecha con
    siete trazos es una marca, no siete. dibujos: [(marca, rect)].

    No se juntan dos colores distintos (el color suele querer decir algo) ni dos
    rayas de renglones distintos: tachar dos renglones seguidos daba un borron
    "dibujado encima del texto" en vez de dos tachados."""
    grupos = [{"marcas": [mk], "rect": pymupdf.Rect(r)} for mk, r in dibujos]
    unidos = True
    while unidos:
        unidos = False
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                a = grupos[i]["rect"] + (-12, -12, 12, 12)
                if a.intersects(grupos[j]["rect"]) and _se_juntan(grupos[i], grupos[j]):
                    grupos[i]["marcas"] += grupos[j]["marcas"]
                    grupos[i]["rect"] |= grupos[j]["rect"]
                    del grupos[j]
                    unidos = True
                    break
            if unidos:
                break
    return grupos


def _se_juntan(a, b):
    if tuple(a["marcas"][0]["color"]) != tuple(b["marcas"][0]["color"]):
        return False
    ta, tb = _trazos(a), _trazos(b)
    if ta and tb and all(_plano(t) for t in ta + tb):
        return abs((a["rect"].y0 + a["rect"].y1) - (b["rect"].y0 + b["rect"].y1)) <= 14   # 7 pt de centro a centro
    return True


def _largo(trazo):
    return sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(trazo, trazo[1:]))


def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _adentro(punto, poligono):
    """True si el punto cae dentro del camino cerrado (regla del rayo)."""
    x, y = punto
    dentro = False
    for (x0, y0), (x1, y1) in zip(poligono, poligono[1:] + poligono[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-9) + x0:
            dentro = not dentro
    return dentro


def _cerca_de(palabras, punto, tope=45.0, renglon=False):
    """La palabra más cercana a un punto (la punta de una flecha), o con
    renglon=True el renglón entero de esa palabra (para una tilde)."""
    if not palabras:
        return ""
    wr, t = min(palabras, key=lambda p: _dist(punto, ((p[0].x0 + p[0].x1) / 2, (p[0].y0 + p[0].y1) / 2)))
    centro = ((wr.x0 + wr.x1) / 2, (wr.y0 + wr.y1) / 2)
    if _dist(punto, centro) > tope + wr.width / 2:
        return ""
    if renglon:
        # Solo las palabras seguidas en ese renglón (no la otra columna).
        fila = sorted([p for p in palabras if abs(p[0].y0 - wr.y0) < 4], key=lambda p: p[0].x0)
        k = fila.index((wr, t))
        i, j = k, k
        while i > 0 and fila[i][0].x0 - fila[i - 1][0].x1 < 28:
            i -= 1
        while j < len(fila) - 1 and fila[j + 1][0].x0 - fila[j][0].x1 < 28:
            j += 1
        return " ".join(p[1] for p in fila[i:j + 1])
    return t


def _trazos(grupo):
    return [tr for mk in grupo["marcas"] for tr in mk["trazos"] if len(tr) >= 2]


def _circulo(grupo, palabras, canaletas=()):
    """Un trazo que se cierra sobre sí mismo: dice qué palabras quedan adentro."""
    trs = _trazos(grupo)
    if len(trs) != 1:
        return None
    tr = trs[0]
    r = grupo["rect"]
    lado = max(r.width, r.height)
    if min(r.width, r.height) < 8 or _dist(tr[0], tr[-1]) > 0.3 * lado or _largo(tr) < 2.2 * lado:
        return None
    dentro = [(wr, t) for wr, t in palabras
              if _adentro(((wr.x0 + wr.x1) / 2, (wr.y0 + wr.y1) / 2), tr)]
    return _juntar(dentro, canaletas) if dentro else ""


def _flecha(grupo, palabras):
    """Un trazo largo con trazos cortos pegados a una punta = flecha.
    Devuelve (de dónde sale, a qué apunta) o None."""
    trs = _trazos(grupo)
    if len(trs) < 2:
        return None
    largo = max(trs, key=_largo)
    L = _largo(largo)
    otros = [tr for tr in trs if tr is not largo]
    if L < 25 or any(_largo(tr) > 0.6 * L for tr in otros):
        return None
    a, b = largo[0], largo[-1]
    if _dist(a, b) < 0.6 * L:
        return None          # el cuerpo de una flecha es casi recto (una casa, no)
    punta = None
    for tr in otros:
        # La cabeza entera tiene que estar pegada a UNA punta del cuerpo.
        esta = a if sum(_dist(p, a) for p in tr) < sum(_dist(p, b) for p in tr) else b
        if max(_dist(p, esta) for p in tr) > 0.35 * L or (punta and esta is not punta):
            return None
        punta = esta
    return (b if punta is a else a), punta


def _flecha_de_un_trazo(grupo):
    """Flecha dibujada sin levantar el mouse: cuerpo recto y la punta como un
    gancho corto. Devuelve (de dónde sale, a qué apunta) o None."""
    trs = _trazos(grupo)
    if len(trs) != 1:
        return None
    tr = trs[0]
    k = max(range(len(tr)), key=lambda i: _dist(tr[0], tr[i]))
    cuerpo = _dist(tr[0], tr[k])
    cola = _largo(tr[k:])
    if (cuerpo < 30 or cola < 5 or cola > 0.6 * cuerpo or not _recta(tr[:k + 1])
            or _dist(tr[k], tr[-1]) > 0.7 * cola):
        return None          # la punta va y vuelve: no es la prolongación de la raya
    return tr[0], tr[k]


def _recta(trazo):
    """Raya recta aunque la mano tiemble: se mide cuánto se aparta de la recta
    entre sus puntas (sumando el largo, el temblor del mouse la hacía "curva")."""
    (ax, ay), (bx, by) = trazo[0], trazo[-1]
    cuerda = _dist(trazo[0], trazo[-1])
    if cuerda < 6:
        return False
    return all(abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / cuerda <= max(3.0, 0.1 * cuerda)
               for x, y in trazo)


def _cruz(grupo, palabras, canaletas):
    """Dos rayas que se cortan en X: las palabras tachadas."""
    trs = _trazos(grupo)
    if len(trs) != 2 or not all(_recta(t) for t in trs):
        return None
    (ax, ay), (bx, by) = trs[0][0], trs[0][-1]
    (cx, cy), (dx, dy) = trs[1][0], trs[1][-1]
    den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    if not den:
        return None
    u = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
    v = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / den
    if not (0.15 < u < 0.85 and 0.15 < v < 0.85):
        return None
    pa = (by - ay) / ((bx - ax) or 1e-9)
    pc = (dy - cy) / ((dx - cx) or 1e-9)
    if pa * pc >= 0 or min(abs(pa), abs(pc)) < 0.08:
        return None
    r = grupo["rect"]
    return _debajo(palabras, r, 0.3, canaletas) or None


def _zona(rect, hoja):
    """"arriba a la derecha", para quien no puede ubicarlo por el texto."""
    if not hoja:
        return ""
    x = (rect.x0 + rect.x1) / 2 / (hoja.width or 1)
    y = (rect.y0 + rect.y1) / 2 / (hoja.height or 1)
    es = idiomas.idioma_actual() != "en"
    fila = (("arriba", "top"), ("a media altura", "middle"), ("abajo", "bottom"))[min(2, max(0, int(y * 3)))]
    col = (("a la izquierda", "left"), ("al centro", "center"), ("a la derecha", "right"))[min(2, max(0, int(x * 3)))]
    return "%s %s" % (fila[0], col[0]) if es else "%s %s" % (fila[1], col[1])


def _de_donde(cola, palabras, hoja):
    cerca = _cerca_de(palabras, cola)
    if cerca:
        return _t("de_cerca") % _esc(cerca)
    return "de " + _t("sin_texto") % _zona(pymupdf.Rect(cola, cola), hoja) \
        if idiomas.idioma_actual() != "en" else \
        "from " + _t("sin_texto") % _zona(pymupdf.Rect(cola, cola), hoja)


def _lugar_de(punto, palabras, hoja):
    cerca = _cerca_de(palabras, punto)
    if cerca:
        return _t("junto_a") % _esc(cerca)
    return _t("sin_texto") % _zona(pymupdf.Rect(punto, punto), hoja)


def _vertical(grupo, renglones):
    """Raya vertical al costado de un párrafo: los renglones que abarca."""
    trs = _trazos(grupo)
    r = grupo["rect"]
    if len(trs) != 1 or r.height < 20 or r.height < 2.5 * r.width:
        return None
    al_lado = [x for x in renglones if x[1] > r.y0 and x[0] < r.y1]
    if not al_lado:
        return ""
    # Solo la columna que tiene pegada: la de la derecha de la raya y, si no hay
    # nada ahí, la de la izquierda.
    derecha = [x for x in al_lado if x[3] >= r.x0 - 2]
    if derecha:
        borde = min(x[3] for x in derecha)
        al_lado = [x for x in derecha if x[3] < borde + 60]
    else:
        borde = max(x[4] for x in al_lado)
        al_lado = [x for x in al_lado if x[4] > borde - 60]
    return " / ".join(x[2] for x in al_lado)


def _tilde(grupo, palabras):
    """Tilde de "listo" (✓): un trazo chico que baja y vuelve a subir."""
    trs = _trazos(grupo)
    r = grupo["rect"]
    if len(trs) != 1 or max(r.width, r.height) > 45 or max(r.width, r.height) < 6:
        return None
    tr = trs[0]
    k = max(range(len(tr)), key=lambda i: tr[i][1])        # el punto más bajo
    if not (0.15 * len(tr) <= k <= 0.7 * len(tr)):
        return None
    if tr[-1][1] > tr[0][1] - 0.2 * r.height or tr[-1][0] <= tr[k][0]:
        return None          # tiene que terminar arriba y a la derecha de la V
    return _cerca_de(palabras, ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), 80.0, renglon=True)


def _raya(grupo, palabras, canaletas=()):
    """Si el dibujo es una raya casi horizontal sobre palabras, devuelve
    (palabras, por dónde pasa). Si no, None."""
    r = grupo["rect"]
    trs = _trazos(grupo)
    if not trs or r.width < 2 * r.height or not all(_plano(t) for t in trs):
        return None
    pts = [p for t in trs for p in t]
    if not pts:
        return None
    y_media = sum(p[1] for p in pts) / len(pts)
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    # Cada renglón que la raya toca de costado, con cómo lo toca. Una raya
    # debajo de un renglón cae casi pegada al de abajo (las cajas de las
    # palabras se tocan), así que se elige por prioridad: tachado, después
    # subrayado, después "por arriba". Sin esto, un subrayado se atribuía al
    # renglón siguiente.
    rangos = (("medio", 0.3, 0.85, 0), ("debajo", 0.85, 1.45, 1), ("arriba", -0.35, 0.3, 2))
    mejor = None
    for ren in _renglones(palabras, canaletas):
        y0 = ren[0]
        linea = [(wr, t) for wr, t in palabras if abs(wr.y0 - y0) < 4
                 and min(wr.x1, x1) - max(wr.x0, x0) > 0.5 * wr.width]
        if not linea:
            continue
        h = max(wr.height for wr, _ in linea) or 1
        rel = (y_media - min(wr.y0 for wr, _ in linea)) / h
        for como, desde, hasta, rango in rangos:
            if desde <= rel <= hasta:
                if mejor is None or rango < mejor[0]:
                    mejor = (rango, como, linea)
                break
    if mejor is None:
        return None
    return _juntar(mejor[2], canaletas), _t(mejor[1])


# ------------------------------------------------------------ la lista ----

def armar(marcas, palabras_por_pagina, rect_marca, hojas=None):
    """Lista ordenada de entradas de la guía.

    marcas: {pagina: [marca]} (formato de anotaciones.guardar)
    palabras_por_pagina: {pagina: [(Rect, texto)]} de la hoja SIN marcas
    rect_marca(marca) -> Rect visible de la marca (el mismo que se guarda)
    hojas: {pagina: Rect visible de la hoja}, para decir en qué zona cae algo
    que no tiene texto cerca.
    Devuelve [{"pagina", "rect", "cab", "det", "ancla_rect" | None}] en orden de lectura.
    """
    entradas = []
    for n, lista in sorted(marcas.items()):
        pal = palabras_por_pagina.get(n, [])
        can = _canaletas(pal)
        ren = _renglones(pal, can)
        dibujos = [(mk, rect_marca(mk)) for mk in lista if mk["tipo"] == "lapiz"]
        for g in _agrupar_dibujos(dibujos):
            entradas.append({"pagina": n, "rect": g["rect"], "clase": "dibujo", "g": g,
                             "pal": pal, "ren": ren, "can": can})
        for mk in lista:
            if mk["tipo"] == "texto" and (mk.get("texto") or "").strip():
                entradas.append({"pagina": n, "rect": rect_marca(mk), "clase": "nota", "mk": mk,
                                 "pal": pal, "ren": ren, "can": can})
            elif mk["tipo"] == "resaltado" and mk.get("rects"):
                entradas.append({"pagina": n, "rect": rect_marca(mk), "clase": "resaltado",
                                 "mk": mk, "pal": pal, "ren": ren, "can": can})
    entradas.sort(key=lambda e: (e["pagina"], round(e["rect"].y0 / 10), e["rect"].x0))
    lista_notas = {n: [mk for mk in lista if mk["tipo"] == "texto"] for n, lista in marcas.items()}

    for i, e in enumerate(entradas, 1):
        rect = e["rect"]
        cab = ""
        ancla = None
        can, hoja = e["can"], (hojas or {}).get(e["pagina"])
        if e["clase"] == "dibujo":
            g = e["g"]
            k = len(_trazos(g)) or len(g["marcas"])
            cab += _t("dibujo") % (_nombre_color(g["marcas"][0]["color"]), k, "" if k == 1 else "s")
            det = None
            cruz = _cruz(g, e["pal"], can)
            # La flecha de varios trazos va antes que la raya: una horizontal con
            # la punta fina también es "todo acostado" y pasaba por tachado.
            flecha = None if cruz else _flecha(g, e["pal"])
            raya = None if cruz or flecha else _raya(g, e["pal"], can)
            circ = None if cruz or raya or flecha else _circulo(g, e["pal"], can)
            if not (cruz or raya or flecha or circ is not None):
                flecha = _flecha_de_un_trazo(g)
            vert = None if cruz or raya or circ is not None or flecha else _vertical(g, e["ren"])
            tilde = None if cruz or raya or circ is not None or flecha or vert else _tilde(g, e["pal"])
            trs = _trazos(g)
            if cruz:
                det = _t("cruz") % _esc(_corto(cruz))
            elif raya:
                det = _t("raya") % (raya[1], _esc(raya[0]))
            elif circ:
                det = _t("circulo") % _esc(_corto(circ))
            elif circ == "":
                det = _t("circulo_vacio") + _t("zona") % _zona(rect, hoja)
            elif flecha:
                cola, punta = flecha
                # Si sale de una nota, se dice de cuál: "sale de cerca de Córdoba"
                # confundía cuando la flecha arrancaba en la nota "Acá nací".
                nota = next((mk for mk in lista_notas.get(e["pagina"], [])
                             if (rect_marca(mk) + (-20, -20, 20, 20)).contains(pymupdf.Point(cola))),
                            None)
                e["nota_origen"] = nota
                desde = (_t("de_la_nota") % _esc(_limpio(nota["texto"]))) if nota else \
                    _de_donde(cola, e["pal"], hoja)
                hacia = _cerca_de(e["pal"], punta)
                det = _t("flecha") % (desde, _esc(hacia) if hacia else
                                      _t("sin_texto") % _zona(pymupdf.Rect(punta, punta), hoja))
            elif vert:
                det = _t("vertical") % _esc(_corto(vert))
            elif tilde:
                det = _t("tilde") % _esc(tilde)
            elif (len(trs) == 1 and _recta(trs[0]) and _dist(trs[0][0], trs[0][-1]) >= 30
                  and not _plano(trs[0]) and rect.height < 2.5 * rect.width):
                det = _t("linea") % (_lugar_de(trs[0][0], e["pal"], hoja),
                                     _lugar_de(trs[0][-1], e["pal"], hoja))
            else:
                debajo = _debajo(e["pal"], rect + (0, -3, 0, 3), 0.25, can)
                if debajo:
                    det = _t("encima_de") % _esc(_corto(debajo))
                else:
                    arr, _alt, aba = _vecinos(e["ren"], rect)
                    det = _t("en_blanco") % (_esc(arr) or _t("nada"),
                                             (_t("y_debajo") % _esc(aba)) if aba else "")
                    det += _t("zona") % _zona(rect, hoja)
            for mk in g["marcas"]:
                if (mk.get("ancla") or {}).get("cita"):
                    det += _t("atado_dibujo") % _esc(_limpio(mk["ancla"]["cita"]))
                    ancla = mk["ancla"]
                    break
        elif e["clase"] == "resaltado":
            mk = e["mk"]
            cab += _t("resaltado") % _nombre_color(mk["color"])
            det = _t("resaltado_det") % _esc(_corto(_limpio(mk.get("cita")) or
                                                    _debajo(e["pal"], rect, 0.5, can)))
        else:
            mk = e["mk"]
            texto = _limpio(mk["texto"])
            if (mk.get("ancla") or {}).get("cita"):
                ancla = mk["ancla"]
                cab += _t("nota_atada")
                det = _t("nota_atada_det") % (_esc(_limpio(ancla["cita"])), _esc(texto))
            else:
                cab += _t("nota_suelta")
                arr, alt, aba = _vecinos(e["ren"], rect)
                det = _t("dice") % _esc(texto)
                tapado = _debajo(e["pal"], rect, 0.5, can)
                if tapado:
                    det += _t("tapa") % _esc(tapado)
                det += _t("ubicacion") % (_esc(arr) or _t("nada"), _esc(alt) or _t("blanco"),
                                          _esc(aba) or _t("nada"))
                if not (arr or alt or aba):
                    det += _t("zona") % _zona(rect, hoja)
        e["cab"], e["det"] = cab, det
        e["ancla_rect"] = (pymupdf.Rect(ancla["rects"][0])
                           if ancla and ancla.get("rects") else None)
    _relacionar(entradas)
    return entradas


def _marcas_de(e):
    return e["g"]["marcas"] if e["clase"] == "dibujo" else [e["mk"]]


def _relacionar(entradas):
    """Lo que une una marca con otra: la referencia que puso la persona, la nota
    de la que sale una flecha y la nota escrita al lado de un dibujo. Sin esto la
    IA recibía las dos cosas sueltas y la referencia no llegaba nunca."""
    numero, por_nombre = {}, {}
    for i, e in enumerate(entradas, 1):
        for mk in _marcas_de(e):
            numero[id(mk)] = i
            if mk.get("nombre"):
                por_nombre[mk["nombre"]] = i
    con_flecha = set()
    for i, e in enumerate(entradas, 1):
        for mk in _marcas_de(e):
            j = por_nombre.get(mk.get("ref") or "")
            if j and j != i:
                e["det"] += _t("se_refiere") % j
        j = numero.get(id(e.get("nota_origen"))) if e.get("nota_origen") else None
        if j:
            entradas[j - 1]["det"] += _t("sale_flecha") % i
            con_flecha.add(j)
    for i, e in enumerate(entradas, 1):
        if e["clase"] != "nota" or i in con_flecha or (e["mk"].get("ancla") or {}).get("cita") \
                or e["mk"].get("ref"):
            continue
        cerca = e["rect"] + (-14, -14, 14, 14)
        j = next((k for k, o in enumerate(entradas, 1) if o["clase"] != "nota"
                  and o["pagina"] == e["pagina"] and cerca.intersects(o["rect"])), None)
        if j:
            e["det"] += _t("al_lado") % j


# ------------------------------------------------- escribir en el PDF ----

def _circulo_pdf(cx, cy, r):
    """Círculo en operadores PDF (cuatro curvas de Bézier)."""
    k = 0.5523 * r
    return ("%.2f %.2f m " % (cx + r, cy)
            + "%.2f %.2f %.2f %.2f %.2f %.2f c " % (cx + r, cy + k, cx + k, cy + r, cx, cy + r)
            + "%.2f %.2f %.2f %.2f %.2f %.2f c " % (cx - k, cy + r, cx - r, cy + k, cx - r, cy)
            + "%.2f %.2f %.2f %.2f %.2f %.2f c " % (cx - r, cy - k, cx - k, cy - r, cx, cy - r)
            + "%.2f %.2f %.2f %.2f %.2f %.2f c h" % (cx + k, cy - r, cx + r, cy - k, cx + r, cy))


def lugar_numero(rect, palabras, ocupados, hoja):
    """Esquina superior izquierda del círculo con número: la posición alrededor
    de la marca que menos texto del documento tapa (antes iba siempre arriba a
    la izquierda y a veces tapaba una palabra). ocupados = recuadros ya usados
    (otros números y marcas) que tampoco conviene tapar."""
    d = 15.0
    cy = (rect.y0 + rect.y1) / 2 - d / 2
    candidatos = [(rect.x0 - d - 1, rect.y0 - d - 1), (rect.x1 + 1, rect.y0 - d - 1),
                  (rect.x0 - d - 2, cy), (rect.x1 + 2, cy),
                  (rect.x0 - d - 1, rect.y1 + 1), (rect.x1 + 1, rect.y1 + 1)]
    mejor = None
    for orden, (x, y) in enumerate(candidatos):
        x = max(1.0, min(x, hoja.width - d - 1))
        y = max(1.0, min(y, hoja.height - d - 1))
        c = pymupdf.Rect(x, y, x + d, y + d)
        tapa = sum(_comun(c, wr) for wr, _t in palabras)
        tapa += 0.5 * sum(_comun(c, o) for o in ocupados)
        if mejor is None or tapa < mejor[0] - 0.01:
            mejor = (tapa, x, y)
    return mejor[1], mejor[2]


def poner_numero(doc, pagina, matriz, x, y, n, autor):
    """Círculo violeta con el número de la marca, como anotación propia.

    Es una FreeText (así trae la letra) con el dibujo reemplazado por un
    círculo, derecho aunque la hoja venga girada. Si el reemplazo falla, queda
    el cuadrado de PyMuPDF con el número: se entiende igual.
    """
    d = 15.0
    x = max(1.0, min(x, pagina.rect.width - d - 1))
    y = max(1.0, min(y, pagina.rect.height - d - 1))
    rect = (pymupdf.Rect(x, y, x + d, y + d) * matriz).normalize()
    annot = pagina.add_freetext_annot(rect, str(n), fontsize=8.5, fontname="helv",
                                      text_color=(1, 1, 1), fill_color=VIOLETA,
                                      border_width=0, align=pymupdf.TEXT_ALIGN_CENTER,
                                      rotate=pagina.rotation)
    annot.set_info(title=autor, content=str(n))
    annot.update()
    doc.xref_set_key(annot.xref, "NM", "(%snum-%d)" % (PREFIJO, n))
    try:
        clase, valor = doc.xref_get_key(annot.xref, "AP/N")
        if clase != "xref":
            return
        xref = int(valor.split()[0])
        bx0, by0, bx1, by1 = (float(v) for v in doc.xref_get_key(xref, "BBox")[1].strip("[]").split())
        cx, cy, r = (bx0 + bx1) / 2, (by0 + by1) / 2, (bx1 - bx0) / 2 - 0.6
        s = str(n)
        letra = 8.5 if n < 100 else 6.5
        ancho = pymupdf.get_text_length(s, fontname="helv", fontsize=letra)
        # El círculo es igual desde cualquier lado; el número va girado al revés
        # que la hoja, para que se lea derecho.
        a, b = {90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(pagina.rotation, (1, 0))
        dx, dy = -ancho / 2, -letra * 0.36
        flujo = ("q 1 1 1 RG 1.2 w %.4f %.4f %.4f rg %s B "
                 "BT /Helv %.2f Tf 1 1 1 rg %d %d %d %d %.2f %.2f Tm (%s) Tj ET Q"
                 % (VIOLETA + (_circulo_pdf(cx, cy, r), letra, a, b, -b, a,
                               cx + a * dx - b * dy, cy + b * dx + a * dy, s)))
        doc.update_stream(xref, flujo.encode("latin-1"))
    except Exception:
        pass


def poner_lazo(doc, pagina, matriz, rect_nota, rect_ancla, n, autor):
    """Línea punteada de la marca a la frase atada: la atadura se ve en la hoja."""
    desde = pymupdf.Point((rect_nota.x0 + rect_nota.x1) / 2,
                          rect_nota.y0 if rect_nota.y0 > rect_ancla.y1 else rect_nota.y1)
    hasta = pymupdf.Point((rect_ancla.x0 + rect_ancla.x1) / 2,
                          rect_ancla.y1 + 1 if rect_nota.y0 > rect_ancla.y1 else rect_ancla.y0 - 1)
    annot = pagina.add_line_annot(desde * matriz, hasta * matriz)
    annot.set_colors(stroke=VIOLETA)
    annot.set_border(width=1.2, dashes=[3, 2])
    annot.set_info(title=autor)
    annot.update()
    doc.xref_set_key(annot.xref, "NM", "(%slazo-%d)" % (PREFIJO, n))


def _guia_pdf(entradas, guias, ancho, alto):
    """La guía como PDF aparte (en memoria). guias = cuántas hojas ocupa la
    guía, para numerar bien "hoja N del PDF"."""
    lista = "\n".join(
        "<p><b>%s</b> · %s · %s %s</p>" % (_t("marca") % i, _t("hoja") % (e["pagina"] + 1 + guias,
                                                                          e["pagina"] + 1),
                                           e["cab"], e["det"])
        for i, e in enumerate(entradas, 1))
    html = """
<div style="font-family: sans-serif; font-size: 10.5pt; line-height: 1.35; color: #222;">
<p style="font-size: 16pt; color: #5a2fbf;"><b>%s</b></p>
<p><i>%s</i></p>
<p>%s</p>
<p>%s</p>
<p style="font-size: 12.5pt; color: #5a2fbf;"><b>%s</b></p>
%s
</div>""" % (_t("titulo"), _t("agregada"), _t("intro") % (guias + 1), _t("como"),
             (_t("n_marcas") % len(entradas)) if len(entradas) != 1 else _t("una_marca"),
             lista)
    # Sin ligaduras: "flecha" y "refiere" se guardaban con una sola letra pegada
    # ("ﬂecha"), y así las recibía la IA y no se podían buscar.
    html = re.sub(r"(?<=f)(?=[fil])(?![^<>]*>)", "<span></span>", html)
    memoria = io.BytesIO()
    escritor = pymupdf.DocumentWriter(memoria)
    story = pymupdf.Story(html)
    caja = pymupdf.Rect(48, 48, ancho - 48, alto - 48)
    mas = True
    while mas:     # muchas marcas no entran en una hoja: se sigue en otra
        dev = escritor.begin_page(pymupdf.Rect(0, 0, ancho, alto))
        mas, _ = story.place(caja)
        story.draw(dev)
        escritor.end_page()
    escritor.close()
    return pymupdf.open("pdf", memoria.getvalue())


def _rotulos(doc):
    try:
        return doc.get_page_labels()
    except Exception:
        return []


def _poner_rotulos(doc, rotulos):
    """Los números de página propios del PDF (i, ii, 1, 2...). Sin esto, agregar y
    sacar la hoja-guía los dejaba repetidos o corridos en cada guardado."""
    try:
        doc.xref_set_key(doc.pdf_catalog(), "PageLabels", "null")
        if rotulos:
            doc.set_page_labels(rotulos)
    except Exception:
        pass


def poner_hoja(doc, entradas):
    """Inserta la hoja-guía (una o más) al principio del PDF."""
    # Del tamaño de la primera hoja pero dentro de lo legible: con una primera
    # hoja chica (una carta de juego, un ticket) la guía no entraba nunca y
    # guardar no terminaba; con un plano salía una hoja gigante casi vacía.
    ancho = max(420.0, min(900.0, doc[0].rect.width))
    alto = max(595.0, min(1200.0, doc[0].rect.height))
    guias = 1
    extra = _guia_pdf(entradas, guias, ancho, alto)
    if extra.page_count != guias:      # ocupó más: se rehace con la numeración justa
        guias = extra.page_count
        extra = _guia_pdf(entradas, guias, ancho, alto)
    rotulos = _rotulos(doc)
    doc.insert_pdf(extra, start_at=0)
    for k in range(extra.page_count):
        doc.xref_set_key(doc[k].xref, CLAVE_PAGINA, "true")
    if rotulos:
        rotulos = [{"startpage": 0, "prefix": PREFIJO, "style": "D", "firstpagenum": 1}] + [
            dict(r, startpage=r["startpage"] + extra.page_count) for r in rotulos]
    _poner_rotulos(doc, rotulos)
    return extra.page_count


def quitar_hojas(doc):
    """Quita las hojas-guía (en memoria). Devuelve cuántas quitó."""
    hojas = []
    for k in range(doc.page_count):
        try:
            if doc.xref_get_key(doc[k].xref, CLAVE_PAGINA)[1] == "true":
                hojas.append(k)
        except Exception:
            continue
    if not hojas:
        return 0
    rotulos = [dict(r, startpage=r["startpage"] - len(hojas)) for r in _rotulos(doc)
               if r.get("prefix") != PREFIJO]
    # Las devoluciones guardadas antes traen numeración repetida que no es del
    # documento ("1, 1, 2..."): si es solo eso, se saca.
    if all(r.get("style") == "D" and not r.get("prefix") and r.get("firstpagenum") == 1
           for r in rotulos):
        rotulos = []
    for k in reversed(hojas):
        doc.delete_page(k)
    _poner_rotulos(doc, [r for r in rotulos if r["startpage"] >= 0])
    return len(hojas)
