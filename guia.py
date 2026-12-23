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
import math
import re
import unicodedata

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
    "roza": {"es": ' También roza: "%s".', "en": ' It also brushes against: "%s".'},
    "en_renglon": {"es": ' Está en el renglón: "%s".', "en": ' It is on the line: "%s".'},
    "mas_arriba": {"es": ' Justo encima dice: "%s".', "en": ' Right above it says: "%s".'},
    "circulo_vacio": {"es": "Es un círculo (una línea que se cierra) sin texto adentro%s.",
                      "en": "It is a circle (a closed line) with no text inside%s."},
    "circulo_casilla": {"es": "Es un círculo (una línea que se cierra) alrededor de una casilla%s.",
                        "en": "It is a circle (a closed line) around a checkbox%s."},
    "flecha": {"es": 'Parece una <b>flecha</b>: sale %s y <b>apunta a</b> <b>"%s"</b>.',
               "en": 'It looks like an <b>arrow</b>: it starts %s and <b>points at</b> <b>"%s"</b>.'},
    "de_la_nota": {"es": 'de la nota "%s"', "en": 'from the note "%s"'},
    "de_cerca": {"es": 'de cerca de "%s"', "en": 'near "%s"'},
    "a_la_nota": {"es": 'Parece una <b>flecha</b>: sale %s y <b>apunta a la nota</b> <b>"%s"</b>, que también es '
                        'de la persona.',
                  "en": 'It looks like an <b>arrow</b>: it starts %s and <b>points at the note</b> <b>"%s"</b>, '
                        'which is also the person\'s.'},
    "vertical_encima": {"es": 'Es una raya vertical que pasa por encima de estos renglones: "%s". Puede querer '
                              'decir que los tacha o solo que los señala: no es seguro.',
                        "en": 'It is a vertical line that runs over these lines of text: "%s". It may mean '
                              'that they are struck out or just pointed at: it is not certain.'},
    "vertical_duda": {"es": 'Es una raya vertical entre dos textos, "%s" (a su izquierda) y "%s" (a su derecha): '
                            'no está claro a cuál marca.',
                      "en": 'It is a vertical line between two texts, "%s" (on its left) and "%s" (on its right): '
                            'it is not clear which one it marks.'},
    "vertical": {"es": 'Es una raya vertical al costado de estos renglones (los marca): "%s".',
                 "en": 'It is a vertical line beside these lines of text (it marks them): "%s".'},
    "tilde": {"es": "Parece una <b>tilde de visto</b> (✓)%s.",
              "en": "It looks like a <b>check mark</b> (✓)%s."},
    # Dónde cae una marca que no está encima de un texto (una tilde, una X en una
    # casilla). Se pega atrás de la frase que dice qué es.
    "en_casilla": {"es": " hecha en una casilla", "en": " made in a checkbox"},
    "sobre_casilla": {"es": ", hecho sobre una casilla", "en": ", made over a checkbox"},
    "junto": {"es": ' junto a <b>"%s"</b>', "en": ' next to <b>"%s"</b>'},
    "altura": {"es": '; a su misma altura: <b>"%s"</b>', "en": '; at its same height: <b>"%s"</b>'},
    "en_celda": {"es": ' en la celda que dice <b>"%s"</b>', "en": ' in the cell that says <b>"%s"</b>'},
    "en_columna": {"es": ' en una celda vacía de la columna <b>"%s"</b>',
                   "en": ' in an empty cell of the column <b>"%s"</b>'},
    "sobre_imagen": {"es": " Cae sobre una imagen del documento: lo que hay ahí no está escrito como texto, se ve "
                           "en la hoja.",
                     "en": " It falls on an image of the document: what is there is not written as text, it can be "
                           "seen on the page."},
    "entre_lados": {"es": ', entre "%s" (a su izquierda) y "%s" (a su derecha): no está claro a cuál '
                          'se refiere',
                    "en": ', between "%s" (on its left) and "%s" (on its right): it is not clear which '
                          'one it refers to'},
    "entre_renglones": {"es": ', entre dos renglones, "%s" y "%s": no está claro a cuál se refiere',
                        "en": ', between two lines, "%s" and "%s": it is not clear which one it refers to'},
    "encima_columna": {"es": '; justo encima: "%s"', "en": '; right above: "%s"'},
    "abarca": {"es": '; abarca la altura de estos renglones: "%s"',
               "en": '; it spans the height of these lines: "%s"'},
    "sin_altura": {"es": ", sin texto a su altura; justo encima: \"%s\"; justo debajo: \"%s\"",
                   "en": ", with no text at its height; right above: \"%s\"; right below: \"%s\""},
    "resaltado": {"es": "<b>resaltado</b> %s.", "en": "<b>highlight</b>, %s."},
    "resaltado_det": {"es": 'La persona resaltó este texto del documento: <b>"%s"</b>.',
                      "en": 'The person highlighted this text of the document: <b>"%s"</b>.'},
    "amarillo": {"es": "amarillo", "en": "yellow"},
    "encima_de": {"es": 'Está dibujado encima de este texto: "%s". La forma se ve en la hoja.',
                  "en": 'It is drawn over this text: "%s". The shape can be seen on the page.'},
    "suelto": {"es": "Es un dibujo sin texto debajo%s. La forma se ve en la hoja.",
               "en": "It is a drawing with no text under it%s. The shape can be seen on the page."},
    "raya_duda": {"es": 'Está dibujado encima de este texto: "%s". Es una raya casi horizontal que pasa por '
                        'el borde de abajo de las letras: puede ser un subrayado o un tachado, no es seguro.',
                  "en": 'It is drawn over this text: "%s". It is a nearly horizontal line along the bottom '
                        'edge of the letters: it may be an underline or a strikethrough, it is not certain.'},
    "raya_entre": {"es": 'Es una raya casi horizontal entre dos renglones, "%s" (arriba) y "%s" (abajo): '
                         'no está claro a cuál se refiere.',
                   "en": 'It is a nearly horizontal line between two lines of text, "%s" (above) and "%s" '
                         '(below): it is not clear which one it refers to.'},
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
    "cruz_casilla": {"es": "Es una <b>cruz (X)</b>%s. Una casilla marcada con una X suele ser la opción elegida.",
                     "en": "It is a <b>cross (X)</b>%s. A checkbox marked with an X is usually the chosen option."},
    "cruz_lado": {"es": "Es una <b>cruz (X)</b>%s. Está al lado del texto, no encima: puede querer decir "
                        "que elige eso o que está mal, no es seguro.",
                  "en": "It is a <b>cross (X)</b>%s. It is beside the text, not over it: it may mean that "
                        "this is chosen or that it is wrong, it is not certain."},
    "cruz_corta": {"es": 'Es una <b>cruz (X)</b> hecha sobre <b>"%s"</b>%s. Puede querer decir que elige '
                         'eso o que lo tacha: no es seguro.',
                   "en": 'It is a <b>cross (X)</b> drawn over <b>"%s"</b>%s. It may mean that this is '
                         'chosen or struck out: it is not certain.'},
    "linea": {"es": "Es una línea recta que va de %s a %s (puede ser una flecha o una unión).",
              "en": "It is a straight line going from %s to %s (it may be an arrow or a connector)."},
    "pasa_por": {"es": ' Pasa por encima de: "%s".', "en": ' It passes over: "%s".'},
    "apunta_duda": {"es": 'Parece una <b>flecha</b>: sale %s y termina entre "%s" y "%s"; no está claro a '
                          'cuál apunta.',
                    "en": 'It looks like an <b>arrow</b>: it starts %s and ends between "%s" and "%s"; it is '
                          'not clear which one it points at.'},
    "quiza_flecha": {"es": ' Puede ser una flecha: la punta queda cerca de "%s".',
                     "en": ' It may be an arrow: its tip ends near "%s".'},
    "junto_a": {"es": 'cerca de "%s"', "en": 'near "%s"'},
    "sin_texto": {"es": "un lugar sin texto (%s de la hoja)", "en": "a spot with no text (%s of the page)"},
    "zona": {"es": " En la hoja está %s.", "en": " On the page it is %s."},
    "se_refiere": {"es": " La persona indicó que esta marca <b>se refiere a la marca %d</b>.",
                   "en": " The person stated that this mark <b>refers to mark %d</b>."},
    "sale_flecha": {"es": " De esta nota sale la flecha de la marca %d.",
                    "en": " The arrow of mark %d starts at this note."},
    "llega_flecha": {"es": " La flecha de la marca %d apunta a esta nota.",
                     "en": " The arrow of mark %d points at this note."},
    "al_lado": {"es": " Está pegada a la marca %d (probablemente la explica).",
                "en": " It sits right next to mark %d (it probably explains it)."},
    "nada": {"es": "(nada)", "en": "(nothing)"},
    "signo": {"es": "un signo", "en": "a symbol"},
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

class Lista(list):
    """Una lista con algo más que contar de la hoja de la que salió."""
    giro = 0.0              # palabras: grados que está ladeada la foto
    centro = (0.0, 0.0)
    verticales = ()         # casillas: las rayas de las tablas, [(x, y0, y1)]
    horizontales = ()       # y [(y, x0, x1)]
    imagenes = ()


def palabras_de(pagina):
    """Palabras de la hoja (sin las marcas propias) con su recuadro.
    Si la hoja es un escaneo, salen del OCR (ver ocr.py).

    Cada recuadro lleva además .base, la altura de la línea donde se apoyan las
    letras: es lo que separa un subrayado pegado al texto de un tachado bajo. El
    recuadro solo no alcanza, porque cada tipo de letra deja otro aire abajo."""
    salida = Lista()
    leidas = ocr.palabras(pagina)
    foto = bool(leidas) and ocr.de_imagen(pagina, leidas)
    if foto:
        leidas = ocr.sin_basura(leidas)
        lugares, salida.giro = ocr.asentar(pagina, leidas)
        salida.centro = pagina.rect.width / 2.0, pagina.rect.height / 2.0
    apoyos = {} if foto or pagina.rotation else _apoyos(pagina)
    for i, w in enumerate(leidas):
        t = _limpio(w[4])
        if t:
            r = pymupdf.Rect(w[:4])
            if foto:
                r = pymupdf.Rect(lugares[i][0])
                r.base = lugares[i][1]
            else:
                r.base = next((y for y, x0, x1 in apoyos.get(round(r.y0), ())
                               if x0 - 1 <= r.x0 <= x1 and r.y0 + 0.5 * r.height < y <= r.y1), None)
            salida.append((r, t))
    return salida


def _apoyos(pagina):
    """{y de arriba: [(línea de apoyo, x0, x1)]} de cada tramo de texto derecho."""
    salida = {}
    try:
        for bloque in pagina.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]:
            for linea in bloque.get("lines", ()):
                if abs(linea["dir"][0] - 1) < 0.01:
                    for tr in linea["spans"]:
                        x0, y0, x1, _y1 = tr["bbox"]
                        for y in {round(y0), round(y0 + 0.3), round(y0 - 0.3)}:
                            salida.setdefault(y, []).append((tr["origin"][1], x0, x1))
    except Exception:
        return {}
    return salida


def _derecho(r, giro, centro):
    """Un recuadro de una foto ladeada, donde estaría con la hoja derecha."""
    x, y = (r.x0 + r.x1) / 2.0, (r.y0 + r.y1) / 2.0
    nx, ny = ocr.girar((x, y), centro, -giro)
    n = pymupdf.Rect(r.x0 + nx - x, r.y0 + ny - y, r.x1 + nx - x, r.y1 + ny - y)
    n.base = r.base + ny - y if getattr(r, "base", None) else None
    return n


def _rayas_de(d, matriz, verticales, horizontales):
    """Anota las rayas derechas de un dibujo del PDF: las líneas de una tabla."""
    r = pymupdf.Rect(d["rect"])
    if r.width < 6 and r.height < 6:
        return
    lineas = []
    for que in d.get("items", ()):
        if que[0] == "l":
            lineas.append((que[1], que[2]))
        elif que[0] == "re":
            x0, y0, x1, y1 = que[1]
            lineas += [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1))]
    for a, b in lineas:
        a, b = pymupdf.Point(a) * matriz, pymupdf.Point(b) * matriz
        if abs(a.x - b.x) < 0.5 and abs(a.y - b.y) > 5:
            verticales.append(((a.x + b.x) / 2, min(a.y, b.y), max(a.y, b.y)))
        elif abs(a.y - b.y) < 0.5 and abs(a.x - b.x) > 5:
            horizontales.append(((a.y + b.y) / 2, min(a.x, b.x), max(a.x, b.x)))


def _celda(x, y, cas):
    """La celda de una tabla dibujada en la que cae un punto: la raya más cercana
    de cada lado. None si le falta alguna."""
    izq = max((v[0] for v in cas.verticales if v[0] <= x and v[1] - 1 <= y <= v[2] + 1), default=None)
    der = min((v[0] for v in cas.verticales if v[0] > x and v[1] - 1 <= y <= v[2] + 1), default=None)
    arr = max((h[0] for h in cas.horizontales if h[0] <= y and h[1] - 1 <= x <= h[2] + 1), default=None)
    aba = min((h[0] for h in cas.horizontales if h[0] > y and h[1] - 1 <= x <= h[2] + 1), default=None)
    if None in (izq, der, arr, aba) or der - izq < 6 or aba - arr < 6:
        return None
    return pymupdf.Rect(izq, arr, der, aba)


def _vecina(c, cas, dx, dy):
    """La celda pegada a otra, del mismo ancho (o alto): es de la misma tabla. Dos
    rayas casi juntas (el borde de cada celda por su lado) se saltan."""
    for salto in (2, 5):
        x = (c.x0 + c.x1) / 2 if not dx else (c.x1 + salto if dx > 0 else c.x0 - salto)
        y = (c.y0 + c.y1) / 2 if not dy else (c.y1 + salto if dy > 0 else c.y0 - salto)
        v = _celda(x, y, cas)
        if v and (abs(v.x0 - c.x0) + abs(v.x1 - c.x1) < 6 if dy else abs(v.y0 - c.y0) + abs(v.y1 - c.y1) < 6):
            return v
    return None


def _celda_de_tabla(punto, cas):
    c = _celda(punto[0], punto[1], cas) if getattr(cas, "verticales", None) else None
    if c and (_vecina(c, cas, 1, 0) or _vecina(c, cas, -1, 0)) and (
            _vecina(c, cas, 0, 1) or _vecina(c, cas, 0, -1)):
        return c
    return None


def _escrito_en(c, palabras):
    return [(wr, t) for wr, t in palabras if c.x0 <= (wr.x0 + wr.x1) / 2 <= c.x1
            and c.y0 <= sum(_letras(wr)) / 2 <= c.y1]


def _titulo_de_columna(punto, cas, fila, filas):
    """Lo que dice la primera celda de la columna en la que cae una marca hecha en
    una celda vacía; None si no hay tabla o no está claro."""
    palabras = [w for f in filas for w in f["ws"]]
    c = _celda_de_tabla(punto, cas)
    if c is not None:
        titulo = None
        for _ in range(60):
            c = _vecina(c, cas, 0, -1)
            if c is None:
                break
            titulo = _escrito_en(c, palabras) or titulo
        return _dice(titulo) if titulo else None
    # Una tabla sin rayas: el primer renglón de arriba con más columnas que este y
    # con las mismas a los costados.
    i = next((k for k, f in enumerate(filas) if f is fila), None)
    if i is None or len(fila["tramos"]) < 2 or any(
            tr[0][0].x0 - 3 <= punto[0] <= tr[-1][0].x1 + 3 for tr in fila["tramos"]):
        return None
    titulo, antes = None, fila
    for f in reversed(filas[:i]):
        if antes["medio"] - f["medio"] > 3.5 * fila["alto"] or len(f["tramos"]) < 2:
            break
        antes = f
        if len(f["tramos"]) > len(fila["tramos"]):
            titulo = f
    if titulo is None or len(titulo["tramos"]) < 3:
        return None
    lugares = [(tr[0][0].x0, tr[-1][0].x1, tr) for tr in titulo["tramos"]]
    ocupadas = set()
    for tr in fila["tramos"]:
        x0, x1 = tr[0][0].x0, tr[-1][0].x1
        k = next((k for k, l in enumerate(lugares) if abs(l[0] - x0) < 6 or abs(l[1] - x1) < 6
                  or abs(l[0] + l[1] - x0 - x1) < 12), None)
        if k is None:
            return None
        ocupadas.add(k)
    lejos = sorted((max(l[0] - punto[0], punto[0] - l[1], 0), k) for k, l in enumerate(lugares))
    if lejos[0][1] in ocupadas or lejos[0][0] > 0.6 * lejos[1][0]:
        return None
    return _dice(lugares[lejos[0][1]][2])


def casillas_de(pagina):
    """Las casillas para marcar de la hoja: cuadraditos o redondeles dibujados y
    las de un formulario. Las escritas con letras ("[ ]", "☐") salen del texto.
    De paso, las rayas de las tablas y dónde hay imágenes."""
    salida = []
    verticales, horizontales, imagenes = [], [], []

    def sirve(r):
        return 5 <= r.width <= 26 and 5 <= r.height <= 26 and 0.7 < r.width / r.height < 1.4

    try:
        for w in pagina.widgets():
            if w.field_type in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
                salida.append(pymupdf.Rect(w.rect) * pagina.rotation_matrix)
    except Exception:
        pass
    try:
        # En un plano hay miles de rayas y mirarlas demora el guardado: ahí las
        # casillas no se buscan y la guía dice solo a qué altura está la marca.
        if len(pagina.read_contents()) < 400000:
            for d in pagina.get_cdrawings():
                r = pymupdf.Rect(d["rect"])
                if sirve(r):
                    salida.append(r * pagina.rotation_matrix)
                _rayas_de(d, pagina.rotation_matrix, verticales, horizontales)
    except Exception:
        pass
    try:
        for info in pagina.get_image_info():
            r = (pymupdf.Rect(info["bbox"]) * pagina.rotation_matrix).normalize()
            if r.width > 12 and r.height > 12:
                imagenes.append(r)
    except Exception:
        pass
    unicas = Lista()
    unicas.verticales, unicas.horizontales, unicas.imagenes = verticales, horizontales, imagenes
    for r in salida:
        r = pymupdf.Rect(r).normalize()
        if not any(_comun(r, u) > 0.5 * min(r.width * r.height, u.width * u.height) for u in unicas):
            unicas.append(r)
    return unicas


_CASILLA = re.compile(r"^(\[[ _.xX]?\]|\([ _.]?\)|[☐☑☒□■◻◼▢❏❐❑❒○◯●⚪⬜🔲🔳])$")
_ROTULO = re.compile(r"^(\(?[A-Za-z0-9]{1,2}[).:]|[-•●▪–])$")


def _casillas_escritas(palabras):
    """Las casillas hechas con letras: "☐", "[]" o "[" y "]" sueltos."""
    salida = []
    for i, (wr, t) in enumerate(palabras):
        if _CASILLA.match(t):
            salida.append(pymupdf.Rect(wr))
        elif t in "[(" and i + 1 < len(palabras):
            otro, cierre = palabras[i + 1]
            if cierre == {"[": "]", "(": ")"}[t] and abs(otro.y0 - wr.y0) < 3 and 0 <= otro.x0 - wr.x1 < 25:
                salida.append(pymupdf.Rect(wr) | otro)
    return salida


def _filas(palabras):
    """Las palabras de cada renglón, de izquierda a derecha, de arriba a abajo. Por
    el centro y no por el borde: una negrita o una letra más grande arranca un
    poco más arriba y, si no, el renglón salía partido o desordenado."""
    filas = []
    for wr, t in sorted(palabras, key=lambda p: (p[0].y0 + p[0].y1, p[0].x0)):
        medio, alto = (wr.y0 + wr.y1) / 2.0, wr.height
        for f in reversed(filas[-4:]):
            if abs(medio - f[0]) <= 0.35 * min(alto, f[1]):
                f[2].append((wr, t))
                break
        else:
            filas.append((medio, alto, [(wr, t)]))
    for f in filas:
        f[2].sort(key=lambda p: p[0].x0)
    return [f[2] for f in filas]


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
    columnas = {}
    for p in ws:
        columnas.setdefault(_columna(p[0], canaletas), []).append(p)
    return " / ".join(" ".join(t for _, t in fila)
                      for _, col in sorted(columnas.items()) for fila in _filas(col))


def _citar(ws, canaletas=()):
    """Como _juntar, sin los corchetes de una casilla escrita."""
    return _juntar([w for w in ws if not _CASILLA.match(w[1]) and w[1] not in "[]()"] or ws, canaletas)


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


# ------------------------------------------------- qué forma tiene un trazo ----
#
# La regla que manda: lo que la persona marcó le llega a la IA como lo quiso
# decir. Cada forma se afirma solo si es clara; ante la duda, "dibujado encima
# de" y el texto, nunca un gesto distinto del que se hizo.

def _plano(trazo):
    """True si el trazo es una raya acostada (un tachado o un subrayado)."""
    xs, ys = [p[0] for p in trazo], [p[1] for p in trazo]
    ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
    if alto >= 14 and _largo(trazo) > 1.6 * ancho:
        return False        # va y vuelve tan separado que rodea: es un óvalo chato
    return ancho >= 2 * alto and alto <= max(9.0, 0.12 * ancho)


def _largo(trazo):
    return sum(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5 for a, b in zip(trazo, trazo[1:]))


def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _adentro(punto, poligono):
    """True si el camino cerrado da la vuelta alrededor del punto. Se cuentan las
    vueltas: un círculo repasado dos veces también encierra."""
    x, y = punto
    vueltas = 0
    for (x0, y0), (x1, y1) in zip(poligono, poligono[1:] + poligono[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-9) + x0:
            vueltas += 1 if y1 > y0 else -1
    return vueltas != 0


def _superficie(trazo):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(trazo, trazo[1:] + trazo[:1]))) / 2.0


def _caja(trazos):
    xs, ys = [p[0] for t in trazos for p in t], [p[1] for t in trazos for p in t]
    return pymupdf.Rect(min(xs), min(ys), max(xs), max(ys))


def _recta(trazo):
    """Raya recta aunque la mano tiemble: se mide cuánto se aparta de la recta
    entre sus puntas (sumando el largo, el temblor del mouse la hacía "curva")."""
    (ax, ay), (bx, by) = trazo[0], trazo[-1]
    cuerda = _dist(trazo[0], trazo[-1])
    if cuerda < 6:
        return False
    return all(abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / cuerda <= max(3.0, 0.1 * cuerda)
               for x, y in trazo)


def _trazos(grupo):
    return [tr for mk in grupo["marcas"] for tr in mk["trazos"] if len(tr) >= 2]


def _letras(wr):
    """(arriba, abajo) del cuerpo de las letras: donde termina una minúscula y la
    línea donde se apoyan."""
    base = getattr(wr, "base", None) or wr.y0 + 0.79 * wr.height
    return wr.y0 + 0.35 * (base - wr.y0), base


def _pasadas(trazos, x):
    """A qué alturas cruzan los trazos la vertical x."""
    salida = []
    for t in trazos:
        for (x0, y0), (x1, y1) in zip(t, t[1:]):
            if x0 <= x < x1 or x1 <= x < x0:
                salida.append(y0 + (y1 - y0) * (x - x0) / (x1 - x0))
    return salida


def _como_la_cruza(trazos, wr, x0, x1):
    """Qué le hacen los trazos a una palabra: 'medio', 'debajo', 'arriba',
    'rodea', 'duda' o None (no la tocan)."""
    alta, base = _letras(wr)
    cuerpo = base - wr.y0
    a, b = max(wr.x0, x0), min(wr.x1, x1)
    votos = {}
    for k in (0.15, 0.4, 0.6, 0.85):
        ys = [y for y in _pasadas(trazos, a + (b - a) * k)
              if wr.y0 - 0.6 * cuerpo <= y <= base + 0.75 * cuerpo]
        if not ys:
            continue
        medio = [y for y in ys if alta <= y < base - 0.1 * cuerpo]
        bajo = [y for y in ys if y >= base - 0.02 * cuerpo]
        alto = [y for y in ys if y < alta]
        if alto and bajo:
            como = "rodea"
        elif len(bajo) == len(ys):
            como = "debajo"
        elif len(alto) == len(ys):
            como = "arriba"
        elif medio and not alto and max(ys) < base + 0.12 * cuerpo:
            como = "medio"          # un ida y vuelta, aunque una pasada quede baja
        elif medio and not bajo and min(ys) > alta - 0.25 * cuerpo:
            como = "medio"
        else:
            como = "duda"
        votos[como] = votos.get(como, 0) + 1
    if not votos:
        return None
    como = max(votos, key=votos.get)
    return como if votos[como] >= 0.6 * sum(votos.values()) else "duda"


def _circulo(grupo, palabras, canaletas=()):
    """Un trazo que se cierra sobre sí mismo: (lo que queda adentro, lo que apenas
    roza), en palabras. None si no es un círculo claro.

    No se afloja cuánto tiene que cerrar: un tachado de ida y vuelta también
    termina cerca de donde empezó. Por eso, además, tiene que pasar por encima y
    por debajo de las letras: el tachado va y viene por adentro."""
    trs = _trazos(grupo)
    if len(trs) != 1:
        return None
    tr = trs[0]
    r = _caja([tr])
    lado = max(r.width, r.height)
    if (min(r.width, r.height) < 8 or _dist(tr[0], tr[-1]) > 0.3 * lado or _largo(tr) < 1.8 * lado
            or _superficie(tr) < 0.6 * r.width * r.height):
        return None
    dentro, roza = [], []
    for wr, t in palabras:
        if not _comun(wr, r):
            continue
        x = (wr.x0 + wr.x1) / 2.0
        alta, base = _letras(wr)
        if _adentro((x, (alta + base) / 2.0), tr):
            # Entera (del borde de las minúsculas a la línea) o apenas mordida.
            if _adentro((x, alta + 0.12 * (base - alta)), tr) and _adentro((x, base - 0.12 * (base - alta)), tr):
                dentro.append((wr, t))
            else:
                roza.append((wr, t))
    # La casilla escrita ("[ ]") no es texto: es lo mismo que rodear una dibujada.
    dentro = [w for w in dentro if not _CASILLA.match(w[1]) and w[1] not in "[]()"]
    roza = [w for w in roza if not _CASILLA.match(w[1]) and w[1] not in "[]()"]
    if roza and not dentro:
        return None                 # corta las letras al medio: no se afirma nada
    return dentro, roza


def _rodeadas(grupo, palabras):
    """Para lo que no tiene una forma clara: las palabras que el dibujo pisa o
    rodea. Con el recuadro entero se nombraba también a los renglones vecinos."""
    trs = _trazos(grupo)
    if not trs:
        return []
    r = _caja(trs)
    salida = []
    for wr, t in palabras:
        if not _comun(wr, r + (-1, -1, 1, 1)):
            continue
        alta, base = _letras(wr)
        x0, x1 = max(wr.x0, r.x0), min(wr.x1, r.x1)
        toca = any(alta - 1 <= y <= base + 2 for k in (0.1, 0.3, 0.5, 0.7, 0.9)
                   for y in _pasadas(trs, x0 + (x1 - x0) * k))
        toca = toca or any(wr.x0 <= x <= wr.x1 and alta <= y <= base for tr in trs for x, y in tr)
        medio = ((wr.x0 + wr.x1) / 2.0, (alta + base) / 2.0)
        if toca or any(len(tr) > 5 and _adentro(medio, tr) for tr in trs):
            salida.append((wr, t))
    return salida


def _corte(a, b):
    """Punto donde se cortan en X dos trazos casi rectos, o None."""
    if not (_recta(a) and _recta(b)):
        return None
    (ax, ay), (bx, by) = a[0], a[-1]
    (cx, cy), (dx, dy) = b[0], b[-1]
    den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    if not den:
        return None
    u = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
    v = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / den
    if not (0.15 < u < 0.85 and 0.15 < v < 0.85):
        return None
    pa = (by - ay) / ((bx - ax) or 1e-9)
    pc = (dy - cy) / ((dx - cx) or 1e-9)
    if pa * pc >= 0 or min(abs(pa), abs(pc)) < 0.03:
        return None
    return ax + u * (bx - ax), ay + u * (by - ay)


def _une(trazo, palabras):
    """True si es una línea que va de un texto a otro por un lugar vacío (unir con
    flechas), y no una raya hecha sobre lo escrito."""
    a, b = trazo[0], trazo[-1]
    if _dist(a, b) < 60 or not _recta(trazo):
        return False
    puntas = [_cerca_quien(palabras, p, 15) for p in (a, b)]
    if None in puntas or puntas[0] is puntas[1]:
        return False
    medio = [(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k) for k in (0.3, 0.4, 0.5, 0.6, 0.7)]
    return sum(1 for p in medio if _cerca_quien(palabras, p, 6) is None) >= 4


def _cruz(grupo):
    """El punto donde se cortan las dos rayas de una X, o None."""
    trs = _trazos(grupo)
    return _corte(*trs) if len(trs) == 2 else None


def _tilde(grupo):
    """Tilde de "listo" (✓): un trazo que baja y vuelve a subir más. Devuelve
    el vértice, o None. Sirve también dibujada al revés, desde la punta larga."""
    trs = _trazos(grupo)
    if len(trs) != 1:
        return None
    tr = trs[0]
    r = _caja(trs)
    if not 6 <= max(r.width, r.height) <= 70 or r.height < 4:
        return None
    if tr[-1][0] < tr[0][0]:
        tr = tr[::-1]
    k = max(range(len(tr)), key=lambda i: tr[i][1])        # el punto más bajo
    corto, largo = _largo(tr[:k + 1]), _largo(tr[k:])
    if corto < 0.08 * largo or corto > largo or corto < 1.5:
        return None
    if tr[-1][1] > tr[0][1] - 0.15 * r.height or tr[-1][0] <= tr[k][0] or tr[0][0] >= tr[k][0]:
        return None          # tiene que terminar arriba y a la derecha de la V
    for brazo in (tr[:k + 1], tr[k:]):
        if len(brazo) > 2 and _largo(brazo) > 1.35 * _dist(brazo[0], brazo[-1]) + 3:
            return None      # un garabato no es una tilde
    return tr[k]


def _raya(grupo, filas):
    """Si el dibujo es una raya casi horizontal sobre palabras: (cómo pasa,
    palabras) o ('entre', palabras de arriba, palabras de abajo). Si no, None."""
    trs = _trazos(grupo)
    r = grupo["rect"]
    if not trs or r.width < 2 * r.height or not all(_plano(t) for t in trs):
        return None
    caja = _caja(trs)
    vistas = []             # (cómo, palabras) de cada renglón que la raya toca
    for fila in filas:
        linea = [(wr, t) for wr, t in fila["ws"] if wr.y0 < caja.y1 + wr.height and wr.y1 > caja.y0 - wr.height
                 and min(wr.x1, caja.x1) - max(wr.x0, caja.x0) > 0.5 * wr.width]
        votos, tocadas = {}, []
        for wr, t in linea:
            como = _como_la_cruza(trs, wr, caja.x0, caja.x1)
            if como:
                votos[como] = votos.get(como, 0) + wr.width
                tocadas.append((wr, t))
        if votos:
            como = max(votos, key=votos.get)
            if votos[como] < 0.65 * sum(votos.values()):
                como = "duda"
            # Tachar "rojo" y "verde" por separado no tacha la "y" del medio.
            vistas.append((como, tocadas if len(trs) > 1 else linea))
    vuelve = caja.height > 5 and any(_largo(t) > 1.35 * caja.width for t in trs)
    for busco in ("medio", "rodea", "duda"):
        for como, linea in vistas:
            if como == busco:
                if vuelve and como != "medio":
                    return "rara", linea    # va por arriba y vuelve por abajo: no es una raya
                return ("medio" if como == "medio" else "duda"), linea
    if vuelve:                  # un óvalo chato a medio cerrar: ni tachado ni subrayado
        encima = _rodeadas(grupo, [w for f in filas for w in f["ws"]]) or (vistas and vistas[0][1])
        return ("rara", encima) if encima else None
    abajo = next((v for v in vistas if v[0] == "debajo"), None)
    arriba = next((v for v in vistas if v[0] == "arriba"), None)
    if abajo and arriba:
        # Entre dos renglones: es un subrayado del de arriba si está más cerca de
        # sus letras que de las del siguiente.
        y = sum(p[1] for t in trs for p in t) / sum(len(t) for t in trs)
        lejos = y - max(_letras(wr)[1] for wr, _ in abajo[1])
        falta = min(_letras(wr)[0] for wr, _ in arriba[1]) - y
        if lejos > 1.3 * falta:
            return "entre", abajo[1], arriba[1]
    if abajo:
        # Justo sobre la línea donde se apoyan las letras cae tanto un tachado
        # bajo como un subrayado pegado: si en promedio va por encima, no se afirma.
        alturas = [(y - _letras(wr)[1]) / (_letras(wr)[1] - wr.y0) for wr, _ in abajo[1]
                   for k in (0.15, 0.4, 0.6, 0.85)
                   for y in _pasadas(trs, max(wr.x0, caja.x0)
                                     + (min(wr.x1, caja.x1) - max(wr.x0, caja.x0)) * k)
                   if abs(y - _letras(wr)[1]) < wr.height]
        if alturas and sum(alturas) < 0:
            return "duda", abajo[1]
        return abajo
    return arriba


# --------------------------------------------------- a qué altura cae algo ----

def _lineas(palabras, canaletas, casillas=()):
    """Los renglones con sus palabras y partidos en tramos: las opciones de un
    mismo renglón ("Sí   No   Después") se nombran por separado."""
    salida = []
    for ws in _filas(palabras):
        columnas = {}
        for w in ws:
            columnas.setdefault(_columna(w[0], canaletas), []).append(w)
        # Un título que cruza la canaleta queda entero (igual que en _renglones).
        if len(columnas) > 1 and any(a[0].x1 > g or b[0].x0 < g for a, b in zip(ws, ws[1:])
                                     for g in canaletas
                                     if (a[0].x0 + a[0].x1) / 2 <= g < (b[0].x0 + b[0].x1) / 2):
            columnas = {0: ws}
        for _, col in sorted(columnas.items()):
            alto = max(w[0].height for w in col)
            tramos, antes = [[col[0]]], col[0]
            for w in col[1:]:
                hueco = w[0].x0 - antes[0].x1
                corta = (hueco > 0.9 * alto
                         or _CASILLA.match(w[1]) or w[1] in "[("
                         or (hueco > 0.55 * alto and _ROTULO.match(w[1]))
                         or any(antes[0].x1 - 2 <= (c.x0 + c.x1) / 2 <= w[0].x0 + 2 and
                                c.y0 < w[0].y1 and c.y1 > w[0].y0 for c in casillas))
                if corta and not (w[1] in ")]" and antes[1] in "[("):
                    tramos.append([])
                tramos[-1].append(w)
                antes = w
            letras = [_letras(w[0]) for w in col]
            medios = sorted((a + b) / 2.0 for a, b in letras)
            salida.append({"ws": col, "tramos": tramos, "alto": alto, "medio": medios[len(medios) // 2],
                           "x0": col[0][0].x0, "x1": max(w[0].x1 for w in col)})
    return salida


def _dice(ws):
    """El texto de un tramo sin los corchetes de su casilla."""
    partes = [t for _, t in ws]
    limpio = [t for t in partes if not _CASILLA.match(t) and t not in "[]()"]
    return " ".join(limpio or partes)


def _ubicar(punto, filas, casillas=(), en_casilla=False):
    """A qué texto corresponde una marca hecha AL LADO: el renglón de su misma
    altura y, si tiene varias opciones, la que está pegada. Dice que no sabe
    cuando queda entre dos. Devuelve {'fila', 'tramo', 'lados', 'renglones'}."""
    x, y = punto
    cerca = []
    for f in filas:
        lejos = max(f["x0"] - x, x - f["x1"], 0)
        cerca.append((abs(f["medio"] - y), lejos, f))
    cerca = [c for c in cerca if c[0] <= 0.75 * c[2]["alto"]]
    if not cerca:
        return None
    d1, lejos, fila = min(cerca, key=lambda c: (c[0] + 0.02 * c[1], c[1]))
    # Con dos columnas, el renglón que vale es el de la columna de la marca.
    otros = [c for c in cerca if c[2] is not fila and abs(c[2]["medio"] - fila["medio"]) > 3
             and c[1] <= lejos + 60]
    if otros:
        d2, _l, otra = min(otros, key=lambda c: c[0])
        if d2 - d1 < 0.3 * abs(otra["medio"] - fila["medio"]):
            return {"renglones": sorted((fila, otra), key=lambda f: f["medio"])}
    utiles = [t for t in fila["tramos"] if any(not _CASILLA.match(w[1]) and w[1] not in "[]()" for w in t)] \
        or fila["tramos"]
    sale = {"fila": fila, "tramo": utiles[0], "varios": len(utiles) > 1, "renglones": None, "lados": None}
    if len(utiles) > 1:
        # Una casilla escrita ("[ ] Sí") es parte de su tramo.
        encima = [t for t in utiles if t[0][0].x0 - 1 <= x <= t[-1][0].x1 + 1]
        if encima:
            sale["tramo"] = encima[0]
            return sale
        izq = [t for t in utiles if t[-1][0].x1 < x]
        der = [t for t in utiles if t[0][0].x0 > x]
        gi = x - izq[-1][-1][0].x1 if izq else 1e9
        gd = der[0][0][0].x0 - x if der else 1e9
        # Entre dos opciones pegadas, la marca toca a la de la izquierda aunque sea
        # de la otra (la gente marca adelante): ahí no se elige.
        lado = ("der" if gd <= 0.5 * gi else
                "izq" if gi <= 0.35 * gd and gd > 2 * fila["alto"] else None)
        if en_casilla:
            # Si el renglón arranca con una casilla, cada una es de lo que sigue;
            # si termina con una, de lo que tiene antes.
            de_la_fila = [c for c in casillas if c.y0 < fila["medio"] < c.y1]
            texto0 = min(t[0][0].x0 for t in utiles)
            texto1 = max(t[-1][0].x1 for t in utiles)
            antes = any((c.x0 + c.x1) / 2 < texto0 + 2 and texto0 - c.x1 < 40 for c in de_la_fila)
            despues = any((c.x0 + c.x1) / 2 > texto1 - 2 and c.x0 - texto1 < 40 for c in de_la_fila)
            if antes != despues and (der if antes else izq):
                lado = "der" if antes else "izq"
        if lado is None:
            sale["lados"] = (izq[-1], der[0])
        sale["tramo"] = der[0] if lado == "der" or not izq else izq[-1]
    return sale


def _donde(punto, filas, ren, rect, casillas=(), en=False):
    """La frase que dice a qué altura cae una marca (se pega atrás de qué es)."""
    u = _ubicar(punto, filas, casillas, en)
    if u is None:
        arr, _alt, aba = _vecinos(ren, rect)
        return _t("sin_altura") % (_esc(_corto(arr, 200)) or _t("nada"), _esc(_corto(aba, 200)) or _t("nada"))
    if u["renglones"]:
        return _t("entre_renglones") % tuple(_esc(_corto(_dice(f["ws"]), 200)) for f in u["renglones"])
    fila = _esc(_corto(_dice(u["fila"]["ws"]), 200))
    if not en or _celda_de_tabla(punto, casillas) is not None:
        # En una tabla manda la celda: "junto a $ 200" nombraba el precio cuando la X
        # estaba en la columna del No.
        c = _celda_de_tabla(punto, casillas)
        dentro = _escrito_en(c, u["fila"]["ws"]) if c is not None else []
        if dentro:
            return _t("en_celda") % _esc(_corto(_dice(dentro), 200)) + _t("altura") % fila
        titulo = _titulo_de_columna(punto, casillas, u["fila"], filas)
        if titulo:
            return _t("en_columna") % _esc(_corto(titulo, 120)) + _t("altura") % fila
    if u["lados"]:
        dicho = _t("entre_lados") % tuple(_esc(_dice(t)) for t in u["lados"])
    elif u["varios"]:
        dicho = _t("junto") % _esc(_corto(_dice(u["tramo"]), 200))
    else:
        dicho = ""
    dicho += _t("altura") % fila
    lejos = max(u["tramo"][0][0].x0 - punto[0], punto[0] - u["tramo"][-1][0].x1, 0)
    if lejos > 40:
        # En una tabla, qué se eligió lo dice el título de la columna.
        arr = _vecinos(ren, rect)[0]
        if arr:
            dicho += _t("encima_columna") % _esc(_corto(arr, 120))
    return dicho


def _casilla_en(punto, rect, casillas):
    """La casilla en la que está hecha una marca, si es una sola."""
    for c in casillas:
        if (c + (-2, -2, 2, 2)).contains(pymupdf.Point(punto)):
            return c
    tocadas = [c for c in casillas if _comun(c, rect) > 0.3 * c.width * c.height]
    return tocadas[0] if len(tocadas) == 1 else None


def _punto_de(forma, punto, rect, casillas):
    """El punto que dice a qué altura quiso marcar: el centro de la casilla si
    está en una; el de una tilde, un poco arriba del vértice (la cola larga sube
    hasta el renglón anterior)."""
    if forma == "tilde":
        punto = (punto[0], punto[1] - min(5.0, 0.5 * rect.height))
    c = _casilla_en(punto, rect, casillas)
    return (((c.x0 + c.x1) / 2.0, (c.y0 + c.y1) / 2.0), True) if c is not None else (punto, False)


# --------------------------------------------------- qué trazos van juntos ----

def _agrupar_dibujos(dibujos, palabras=(), filas=(), casillas=()):
    """Trazos que se tocan (12 pt de margen) son UN dibujo: una cara hecha con
    siete trazos es una marca, no siete. dibujos: [(marca, rect)].

    No se juntan dos colores distintos (el color suele querer decir algo), dos
    rayas de renglones distintos, un círculo que encierra texto con otra cosa, ni
    dos marcas completas (una tilde, una X) de opciones distintas: con las
    casillas de tres renglones seguidos marcadas salía un solo borrón."""
    grupos = [{"marcas": [mk], "rect": pymupdf.Rect(r)} for mk, r in dibujos]
    # Primero las X: sus dos rayas van juntas antes de mirar a los vecinos. De las
    # que se cortan, la pareja es la que se corta más por el medio.
    cruces = []
    for i, gi in enumerate(grupos):
        ti = _trazos(gi)
        for j in range(i + 1, len(grupos)):
            tj = _trazos(grupos[j])
            if (len(ti) == len(tj) == 1 and _mismo_color(gi, grupos[j])
                    and gi["rect"].intersects(grupos[j]["rect"])
                    and 0.5 < _largo(ti[0]) / (_largo(tj[0]) or 1e-9) < 2.0):
                p = _corte(ti[0], tj[0])
                if p and not (_une(ti[0], palabras) and _une(tj[0], palabras)):
                    cruces.append((sum(abs(_dist(p, t[0]) / _dist(t[0], t[-1]) - 0.5)
                                       for t in (ti[0], tj[0])), i, j))
    usados = set()
    for _, i, j in sorted(cruces):
        if not {i, j} & usados:
            usados |= {i, j}
            grupos[i]["marcas"] += grupos[j]["marcas"]
            grupos[i]["rect"] |= grupos[j]["rect"]
            grupos[j] = None
    grupos = [g for g in grupos if g]
    for g in grupos:
        g["cual"] = _opcion_de(g, palabras, filas, casillas)
    _armar_flechas(grupos)
    # Primero lo que se toca y recién después lo que está cerca: el palito de una
    # letra es de su letra y no de la de arriba.
    margen, unidos = 3, True
    while unidos or margen == 3:
        if not unidos:
            margen = 12
        unidos = False
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                a = grupos[i]["rect"] + (-margen, -margen, margen, margen)
                if a.intersects(grupos[j]["rect"]) and _se_juntan(grupos[i], grupos[j], filas, palabras):
                    grupos[i]["marcas"] += grupos[j]["marcas"]
                    grupos[i]["rect"] |= grupos[j]["rect"]
                    ci, cj = grupos[i]["cual"], grupos[j]["cual"]
                    if ci and cj and ci[0] == cj[0] == "raya":
                        ci = "raya", (ci[1][0], ci[1][1] | cj[1][1])
                    grupos[i]["cual"] = ci or cj
                    del grupos[j]
                    unidos = True
                    break
            if unidos:
                break
    return grupos


def _armar_flechas(grupos):
    """Junta cada cuerpo de flecha con los trazos de su punta, antes de mirar a los
    vecinos: un tachado al lado de una flecha se llevaba la punta o se perdía."""
    candidatas = []
    for i, g in enumerate(grupos):
        s = _trazos(g)
        if len(s) != 1:
            continue
        for j, h in enumerate(grupos):
            t = _trazos(h)
            if i == j or len(t) != 1 or not _mismo_color(g, h):
                continue
            L = _largo(t[0])
            if L < 25 or _largo(s[0]) > 0.6 * L or _dist(t[0][0], t[0][-1]) < 0.6 * L:
                continue
            for punta, cola in ((t[0][0], t[0][-1]), (t[0][-1], t[0][0])):
                cerca = min(_dist(p, punta) for p in s[0])
                if _es_cabeza(s[0], punta, cola, L) and (g["cual"] is None or cerca <= 4):
                    candidatas.append((cerca, i, j, punta))
    puestas, cuerpos, dos_puntas = set(), {}, set()
    for _c, i, j, punta in sorted(candidatas, key=lambda c: c[0]):
        if i in puestas or i in cuerpos or j in puestas:
            continue
        if cuerpos.get(j, (punta,))[0] is not punta:
            dos_puntas.add(j)       # una flecha para cada lado: no se elige uno
            continue
        puestas.add(i)
        cuerpos.setdefault(j, (punta, []))[1].append(i)
    for j, (_p, cabeza) in cuerpos.items():
        if j in dos_puntas:
            continue
        junto = {"marcas": sum((grupos[i]["marcas"] for i in cabeza), list(grupos[j]["marcas"]))}
        if _flecha(junto):
            grupos[j]["marcas"] = junto["marcas"]
            grupos[j]["cual"] = "flecha", id(grupos[j])
            for i in cabeza:
                grupos[j]["rect"] |= grupos[i]["rect"]
                grupos[i]["marcas"] = []
    grupos[:] = [g for g in grupos if g["marcas"]]


def _abierto(tr, r):
    """True si el trazo rodea algo sin llegar a cerrarse."""
    lado, hueco = max(r.width, r.height), _dist(tr[0], tr[-1])
    return (_largo(tr) > 1.4 * lado and hueco < 0.6 * lado) or (
        _largo(tr) > 1.8 * lado and hueco < 0.85 * lado and _superficie(tr) > 0.55 * r.width * r.height)


def _opcion_de(g, palabras, filas, casillas):
    """Si el dibujo ya es una marca completa por sí sola, a qué texto va; None si
    puede ser un pedazo de algo más grande (la punta de una flecha, una cara)."""
    circ = _circulo(g, palabras)
    if circ and circ[0]:
        return "circulo", id(circ[0][0][0])
    r = g["rect"]
    trs = _trazos(g)
    if circ is None and len(trs) == 1 and _abierto(trs[0], r):
        # Un círculo sin cerrar: no se afirma que lo sea, pero tampoco es un
        # pedazo de la marca del renglón vecino. Vale igual alrededor de una casilla.
        dentro = [w for w in palabras if _comun(w[0], r)
                  and _adentro(((w[0].x0 + w[0].x1) / 2, sum(_letras(w[0])) / 2), trs[0])]
        dentro += [(c, "") for c in casillas if _comun(c, r)
                   and _adentro(((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2), trs[0])]
        if dentro:
            return "circulo", id(dentro[0][0])
    raya = _raya(g, filas) if filas else None
    if raya and raya[0] != "arriba" and raya[1]:
        # Por renglón: dos rayas sobre la misma frase son un solo tachado. De las
        # opciones de un renglón, cuáles: tachar la A y la B son dos tachados.
        i = next(i for i, f in enumerate(filas) if any(w[0] is raya[1][0][0] for w in f["ws"]))
        return "raya", (i, frozenset(k for k, tr in enumerate(filas[i]["tramos"])
                                     if any(w[0] is x[0] for w in raya[1] for x in tr)))
    if _flecha(g) or _flecha_de_un_trazo(g, segura=True):
        return "flecha", id(g)
    if len(trs) == 1 and _une(trs[0], palabras):
        return "linea", id(g)
    forma, punto = "cruz", _cruz(g)
    if punto is None:
        forma, punto = "tilde", _tilde(g)
    if punto is None and circ is not None and _casilla_en(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), r, casillas):
        forma, punto = "circulito", ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
    if punto is None:
        return None
    punto, en = _punto_de(forma, punto, r, casillas)
    u = _ubicar(punto, filas, casillas, en)
    if u is None:
        return None
    if u["renglones"]:
        return forma, "%.0f" % (punto[1] / 6)       # no se sabe de cuál, pero es una marca
    return forma, id(u["tramo"][0][0])


def _mismo_color(a, b):
    return tuple(a["marcas"][0]["color"]) == tuple(b["marcas"][0]["color"])


def _misma_marca(a, b):
    """Dos dibujos que ya son una marca completa: ¿son la misma, repasada?"""
    (fa, ca), (fb, cb) = a["cual"], b["cual"]
    if fa != fb:
        return False
    if fa == "raya":
        return ca[0] == cb[0] and bool(ca[1] & cb[1])
    if fa in ("cruz", "tilde"):
        # Dos X al lado de la misma opción son dos marcas; una encima de la otra, una.
        ra, rb = a["rect"], b["rect"]
        return ca == cb and _comun(ra, rb) > 0.4 * min(ra.width * ra.height, rb.width * rb.height)
    return ca == cb


def _otro_renglon(a, b, filas, palabras):
    """True si son dos cosas escritas a mano al lado de renglones distintos: un 2, un
    1 y un 3 puestos en tres opciones seguidas no son un solo dibujo."""
    if a["rect"].y0 > b["rect"].y0:
        a, b = b, a
    ra, rb = a["rect"], b["rect"]
    if rb.y0 - ra.y1 < 3 or min(ra.height, rb.height) < 6:
        return False
    suyas = []
    for r in (ra, rb):
        medio = (r.y0 + r.y1) / 2.0
        f = min(filas, key=lambda f: abs(f["medio"] - medio), default=None)
        if f is None or r.height > 1.8 * f["alto"] or abs(f["medio"] - medio) > 0.45 * f["alto"]:
            return False
        suyas.append(f)
    return abs(suyas[0]["medio"] - suyas[1]["medio"]) > 3 and not _rodeadas(a, palabras) \
        and not _rodeadas(b, palabras)


def _pega_con(raya, otro):
    """True si el otro dibujo puede ser parte de la misma figura que la raya: sale de
    una de sus puntas (una caja) o es un garabato sobre lo mismo. Si solo pasa
    cerca, el tachado queda como tachado."""
    if any(_dist(p, q) <= 6 for t in _trazos(raya) for u in _trazos(otro)
           for p in (t[0], t[-1]) for q in (u[0], u[-1])):
        return True
    r, o = raya["rect"], otro["rect"]
    return (o.height <= 22 and abs(r.y0 + r.y1 - o.y0 - o.y1) <= 12
            and min(r.x1, o.x1) - max(r.x0, o.x0) > 0.5 * o.width)


def _se_juntan(a, b, filas=(), palabras=()):
    if not _mismo_color(a, b):
        return False
    ta, tb = _trazos(a), _trazos(b)
    if a["cual"] and b["cual"] and not _misma_marca(a, b):
        return False
    formas = [g["cual"][0] if g["cual"] else None for g in (a, b)]
    if "flecha" in formas:
        return False
    if filas and _otro_renglon(a, b, filas, palabras):
        return False
    if formas[0] == "raya" and formas[1] is None and not all(_plano(t) for t in tb) and not _pega_con(a, b):
        return False
    if formas[1] == "raya" and formas[0] is None and not all(_plano(t) for t in ta) and not _pega_con(b, a):
        return False
    if ta and tb and all(_plano(t) for t in ta + tb):
        return abs((a["rect"].y0 + a["rect"].y1) - (b["rect"].y0 + b["rect"].y1)) <= 14   # 7 pt de centro a centro
    return "circulo" not in [c[0] for c in (a["cual"], b["cual"]) if c]


# ---------------------------------------------------------------- flechas ----

def _lejos(punto, wr):
    """Distancia de un punto a las letras de una palabra (0 si cae encima)."""
    alta, base = _letras(wr)
    alta -= 0.25 * (base - alta)
    return (max(wr.x0 - punto[0], punto[0] - wr.x1, 0) ** 2
            + max(alta - punto[1], punto[1] - base, 0) ** 2) ** 0.5


def _cerca_quien(palabras, punto, tope):
    """El recuadro de la palabra más cercana a un punto, o None si no hay cerca."""
    mejor = min((p[0] for p in palabras), key=lambda wr: _lejos(punto, wr), default=None)
    return mejor if mejor is not None and _lejos(punto, mejor) <= tope else None


def _cerca_de(palabras, punto, tope=45.0):
    """La palabra más cercana a un punto."""
    mejor = min(palabras, key=lambda p: _lejos(punto, p[0]), default=None)
    return mejor[1] if mejor and _lejos(punto, mejor[0]) <= tope else ""


def _apunta(filas, cola, punta):
    """A qué apunta una flecha: [(palabra, tramo)], uno solo si está claro. Vale lo
    que está cerca de la punta y siguiendo su dirección, no lo que quedó atrás."""
    d = _dist(cola, punta) or 1.0
    dx, dy = (punta[0] - cola[0]) / d, (punta[1] - cola[1]) / d
    mejores = []
    for f in filas:
        for tramo in f["tramos"]:
            puntaje, palabra = 1e9, None
            for wr, t in tramo:
                lejos = _lejos(punta, wr)
                if lejos > 45 or _CASILLA.match(t) or t in "[]()":
                    continue
                alta, base = _letras(wr)
                # El punto de la palabra más cercano a la punta, visto desde ella.
                vx = min(max(punta[0], wr.x0), wr.x1) - punta[0]
                vy = min(max(punta[1], alta), base) - punta[1]
                adelante = vx * dx + vy * dy
                costado = abs(vx * dy - vy * dx)
                p = lejos + 0.6 * costado + (12 if lejos > 2 and adelante < 0 else 0)
                if p < puntaje:
                    puntaje, palabra = p, t
            if palabra is not None:
                mejores.append((puntaje, palabra, tramo))
    mejores.sort(key=lambda m: m[0])
    if len(mejores) > 1 and mejores[0][0] > 0.5 and mejores[1][0] < 1.5 * mejores[0][0] + 2:
        return mejores[:2]
    return mejores[:1]


def _es_cabeza(tr, punta, cola, largo):
    """True si un trazo corto es parte de la punta de una flecha: sale de la punta y
    va hacia atrás en diagonal. El palito de una T va atravesado y el punto de una
    i sigue de largo: no lo son."""
    if min(_dist(p, punta) for p in tr) > max(6.0, 0.12 * largo) \
            or max(_dist(p, punta) for p in tr) > 0.35 * largo:
        return False
    puntas = [p for p in (tr[0], tr[-1]) if _dist(p, punta) > 5] or [max(tr, key=lambda p: _dist(p, punta))]
    atras = math.atan2(cola[1] - punta[1], cola[0] - punta[0])
    for p in puntas:
        giro = abs(math.degrees(math.atan2(p[1] - punta[1], p[0] - punta[0]) - atras)) % 360
        if not 6 <= min(giro, 360 - giro) <= 74:
            return False
    return True


def _flecha(grupo):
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
        if not _es_cabeza(tr, esta, b if esta is a else a, L) or (punta and esta is not punta):
            return None
        punta = esta
    return (b if punta is a else a), punta


def _flecha_de_un_trazo(grupo, segura=False):
    """Flecha dibujada sin levantar el mouse: cuerpo recto y la punta como un
    gancho corto. Devuelve (de dónde sale, a qué apunta) o None. segura: solo con
    los dos ganchos (vuelve a pasar por la punta); con uno se parece a una tilde."""
    trs = _trazos(grupo)
    if len(trs) != 1:
        return None
    tr = trs[0]
    # La punta: la primera vez que llega al lugar más lejano (los dos ganchos de la
    # cabeza vuelven a pasar por ahí).
    tope = max(_dist(tr[0], p) for p in tr)
    k = next(i for i, p in enumerate(tr) if _dist(tr[0], p) >= tope - 3)
    while k + 1 < len(tr) and _dist(tr[0], tr[k + 1]) > _dist(tr[0], tr[k]):
        k += 1
    cuerpo = _dist(tr[0], tr[k])
    cola = _largo(tr[k:])
    if (cuerpo < 30 or cola < 5 or cola > 1.1 * cuerpo or not _recta(tr[:k + 1])
            or max(_dist(tr[k], p) for p in tr[k:]) > 0.35 * cuerpo + 4):
        return None
    if _dist(tr[k], tr[-1]) > 0.7 * cola:
        return None          # la punta va y vuelve: no es la prolongación de la raya
    if segura:
        lejos = [i for i in range(k, len(tr)) if _dist(tr[k], tr[i]) > 5]
        if not lejos or not any(_dist(tr[k], p) < 4 for p in tr[lejos[0]:]):
            return None
    return tr[0], tr[k]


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


def _vertical(grupo, filas):
    """Raya vertical al costado de un párrafo (o encima): la frase que lo dice, o
    None. Va con el texto que tiene más cerca: a la derecha de la primera columna se
    la daba a la segunda."""
    trs = _trazos(grupo)
    r = grupo["rect"]
    if len(trs) != 1 or r.height < 20 or r.height < 2.5 * r.width:
        return None
    xs = sorted(p[0] for p in trs[0])
    x = xs[len(xs) // 2]
    # Los que abarca de verdad: los recuadros de dos renglones seguidos se pisan,
    # y con solo tocarlos se citaba también al vecino de arriba y al de abajo.
    al_lado = [f for f in filas if r.y0 - 1 <= (f["ws"][0][0].y0 + f["ws"][0][0].y1) / 2.0 <= r.y1 + 1]
    encima, izq, der = [], [], []
    for f in al_lado:
        antes = [w for w in f["ws"] if (w[0].x0 + w[0].x1) / 2 < x]
        luego = [w for w in f["ws"] if (w[0].x0 + w[0].x1) / 2 >= x]
        if any(w[0].x0 + 1.5 < x < w[0].x1 - 1.5 for w in f["ws"]) or (
                antes and luego and luego[0][0].x0 - antes[-1][0].x1 < 0.8 * f["alto"]):
            encima.append(f["ws"])
        else:
            izq += [antes] if antes else []
            der += [luego] if luego else []

    def dicho(partes):
        return _esc(_corto(" / ".join(" ".join(t for _, t in ws) for ws in partes)))

    if encima and 2 * len(encima) >= len(al_lado):
        return _t("vertical_encima") % dicho(encima)
    # Solo la columna que tiene pegada a cada lado.
    gi = gd = 1e9
    if izq:
        pegado = max(izq, key=lambda ws: ws[-1][0].x1)
        gi = x - pegado[-1][0].x1
        izq = [ws for ws in izq if ws[-1][0].x1 > pegado[0][0].x0]
    if der:
        pegado = min(der, key=lambda ws: ws[0][0].x0)
        gd = pegado[0][0].x0 - x
        der = [ws for ws in der if ws[0][0].x0 < pegado[-1][0].x1]
    if not izq and not der:
        return None
    if gd <= 0.6 * gi:
        return _t("vertical") % dicho(der)
    if gi <= 0.6 * gd:
        return _t("vertical") % dicho(izq)
    return _t("vertical_duda") % (dicho(izq), dicho(der))


# ------------------------------------------------------------ la lista ----

def armar(marcas, palabras_por_pagina, rect_marca, hojas=None, casillas=None):
    """Lista ordenada de entradas de la guía.

    marcas: {pagina: [marca]} (formato de anotaciones.guardar)
    palabras_por_pagina: {pagina: [(Rect, texto)]} de la hoja SIN marcas
    rect_marca(marca) -> Rect visible de la marca (el mismo que se guarda)
    hojas: {pagina: Rect visible de la hoja}, para decir en qué zona cae algo
    que no tiene texto cerca.
    casillas: {pagina: [Rect]} las casillas dibujadas de la hoja (casillas_de).
    Devuelve [{"pagina", "rect", "cab", "det", "ancla_rect" | None}] en orden de lectura.
    """
    entradas = []
    lista_notas = {}
    for n, lista in sorted(marcas.items()):
        pal = palabras_por_pagina.get(n, [])
        en_hoja = rect_marca
        if getattr(pal, "giro", 0):
            # Una foto apenas torcida: todas las cuentas se hacen con la hoja derecha
            # (las palabras y las marcas), y al final cada marca vuelve a su lugar.
            giro, centro = pal.giro, pal.centro
            pal = [(_derecho(wr, giro, centro), t) for wr, t in pal]
            lista = [dict(mk, trazos=[[ocr.girar(p, centro, -giro) for p in tr] for tr in mk["trazos"]])
                     if mk["tipo"] == "lapiz" else mk for mk in lista]

            def en_hoja(mk, giro=giro, centro=centro):
                r = pymupdf.Rect(rect_marca(mk))
                return r if mk["tipo"] == "lapiz" else _derecho(r, giro, centro)
        else:
            giro = 0
        lista_notas[n] = [mk for mk in lista if mk["tipo"] == "texto"], en_hoja
        desde = len(entradas)
        can = _canaletas(pal)
        ren = _renglones(pal, can)
        dibujadas = (casillas or {}).get(n, ())
        # El cuadradito de un calendario, con su número adentro, no es una casilla.
        cas = Lista([c for c in dibujadas if not _escrito_en(c, pal) or _celda_de_tabla(
            ((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2), dibujadas) is None] + _casillas_escritas(pal))
        for k in ("verticales", "horizontales", "imagenes"):
            setattr(cas, k, getattr(dibujadas, k, ()))
        fil = _lineas(pal, can, cas)
        dibujos = [(mk, en_hoja(mk)) for mk in lista if mk["tipo"] == "lapiz"]
        for g in _agrupar_dibujos(dibujos, pal, fil, cas):
            entradas.append({"pagina": n, "rect": g["rect"], "clase": "dibujo", "g": g,
                             "pal": pal, "ren": ren, "can": can, "fil": fil, "cas": cas})
        for mk in lista:
            if mk["tipo"] == "texto" and (mk.get("texto") or "").strip():
                entradas.append({"pagina": n, "rect": en_hoja(mk), "clase": "nota", "mk": mk,
                                 "pal": pal, "ren": ren, "can": can, "fil": fil})
            elif mk["tipo"] == "resaltado" and mk.get("rects"):
                entradas.append({"pagina": n, "rect": en_hoja(mk), "clase": "resaltado",
                                 "mk": mk, "pal": pal, "ren": ren, "can": can})
        if giro:
            for e in entradas[desde:]:
                e["giro"] = giro, centro
    entradas.sort(key=lambda e: (e["pagina"], round(e["rect"].y0 / 10), e["rect"].x0))

    for i, e in enumerate(entradas, 1):
        rect = e["rect"]
        cab = ""
        ancla = None
        can, hoja = e["can"], (hojas or {}).get(e["pagina"])
        if e["clase"] == "dibujo":
            g = e["g"]
            k = len(_trazos(g)) or len(g["marcas"])
            cab += _t("dibujo") % (_nombre_color(g["marcas"][0]["color"]), k, "" if k == 1 else "s")
            det = _describir(e, hoja, *lista_notas[e["pagina"]])
            if e["cas"].imagenes and not _rodeadas(g, e["pal"]):
                medio = pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
                # Si lo que hay en la imagen se pudo leer (un escaneo), sí está como texto.
                if any(im.contains(medio) and sum(1 for wr, _t in e["pal"] if im.contains(wr)) < 3
                       for im in e["cas"].imagenes):
                    det += _t("sobre_imagen")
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
                arr, alt, aba = _vecinos_de_nota(e, rect)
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
    for e in entradas:
        if e.get("giro"):           # el número va al lado de la marca tal como se ve
            giro, centro = e["giro"]
            if e["clase"] == "dibujo":
                trs = [[ocr.girar(p, centro, giro) for p in tr] for mk in e["g"]["marcas"] for tr in mk["trazos"]]
                e["rect"] = (_caja(trs) if trs else e["rect"]) + (-1, -1, 1, 1)
            else:
                e["rect"] = pymupdf.Rect(rect_marca(e["mk"]))
    return entradas


def _describir(e, hoja, notas, rect_marca):
    """Qué es un dibujo y sobre qué texto cae. Va de lo que no deja dudas a lo que
    sí: lo que no tiene una forma clara termina en "dibujado encima de"."""
    g, pal, can, fil, ren, cas, rect = (e[k] for k in ("g", "pal", "can", "fil", "ren", "cas", "rect"))
    trs = _trazos(g)
    if not trs:
        return _t("suelto") % _donde(((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2), fil, ren, rect)
    caja = _caja(trs)
    centro = ((caja.x0 + caja.x1) / 2.0, (caja.y0 + caja.y1) / 2.0)

    punto = _cruz(g)
    if punto:
        return _dice_cruz(punto, caja, pal, can, fil, ren, cas)
    circ = _circulo(g, pal)
    if circ and circ[0]:
        dentro, roza = circ
        det = _t("circulo") % _esc(_corto(_citar(dentro, can)))
        if roza:
            det += _t("roza") % _esc(_corto(_citar(roza, can), 160))
        return det + _contexto(dentro, fil, ren)
    # La flecha de varios trazos va antes que la raya: una horizontal con la punta
    # fina también es "todo acostado" y pasaba por tachado.
    flecha = _flecha(g)
    raya = None if flecha else _raya(g, fil)
    if raya is not None:
        if _flecha_de_un_trazo(g):          # ¿raya o flecha? no se afirma
            raya = None if raya[0] == "arriba" else ("rara", raya[1])
            hacia = _apunta(fil, *_flecha_de_un_trazo(g)) if raya else None
            if hacia:
                return _t("encima_de") % _esc(_citar(raya[1])) + _t("quiza_flecha") % \
                    " / ".join(_esc(_corto(_dice(h[2]), 160)) for h in hacia)
    if raya:
        if raya[0] == "entre":
            return _t("raya_entre") % (_esc(_citar(raya[1])), _esc(_citar(raya[2])))
        if raya[0] == "duda":
            return _t("raya_duda") % _esc(_citar(raya[1]))
        if raya[0] in ("medio", "debajo", "arriba"):
            return _t("raya") % (_t(raya[0]), _esc(_citar(raya[1]))) + _contexto(raya[1], fil, ren)
        return _t("encima_de") % _esc(_citar(raya[1]))
    flecha = flecha or _flecha_de_un_trazo(g, segura=True)
    tilde = None if flecha else _tilde(g)
    if tilde:
        p, en = _punto_de("tilde", tilde, caja, cas)
        return _t("tilde") % ((_t("en_casilla") if en else "") + _donde(p, fil, ren, caja, cas, en))
    if circ is not None and not flecha:
        p, en = _punto_de("circulo", centro, caja, cas)
        return _t("circulo_casilla" if en else "circulo_vacio") % _donde(p, fil, ren, caja, cas, en) \
            + _t("zona") % _zona(rect, hoja)
    flecha = flecha or _flecha_de_un_trazo(g)
    if flecha:
        return _dice_flecha(e, flecha, hoja, notas, rect_marca)
    vert = _vertical(g, fil)
    if vert:
        return vert
    encima = _rodeadas(g, pal)
    if (len(trs) == 1 and _recta(trs[0]) and _dist(trs[0][0], trs[0][-1]) >= 30
            and not _plano(trs[0]) and rect.height < 2.5 * rect.width):
        det = _t("linea") % (_lugar_de(trs[0][0], pal, hoja), _lugar_de(trs[0][-1], pal, hoja))
        return det + (_t("pasa_por") % _esc(_corto(_citar(encima, can))) if encima else "")
    if encima:
        return _t("encima_de") % _esc(_corto(_citar(encima, can))) + _contexto(encima, fil, ren)
    p, en = _punto_de("", centro, caja, cas)
    alt = _vecinos(ren, caja)[1]
    if not en and " / " in alt and caja.height > 20:
        # Algo grande sin forma clara: decir solo el renglón del medio sería elegir.
        return _t("suelto") % (_t("abarca") % _esc(_corto(alt))) + _t("zona") % _zona(rect, hoja)
    return _t("suelto") % ((_t("sobre_casilla") if en else "") + _donde(p, fil, ren, caja, cas, en)) \
        + _t("zona") % _zona(rect, hoja)


def _contexto(ws, filas, ren):
    """Cuando lo marcado es muy corto ("A)", "Sí"), en qué renglón está y qué hay
    encima: en una hoja con varias preguntas hay un "A)" y un "Sí" en cada una."""
    if sum(len(t) for _, t in ws) > 14:
        return ""
    f = next((f for f in filas if any(w[0] is ws[0][0] for w in f["ws"])), None)
    if f is None:
        return ""
    # Con varias opciones en el renglón, las que toca (y no el renglón entero).
    entero = " ".join(_dice(tr) for tr in f["tramos"] if any(w[0] is x[0] for w in ws for x in tr)) \
        or _dice(f["ws"])
    det = _t("en_renglon") % _esc(_corto(entero, 200)) if entero != _dice(ws) else ""
    if len(entero) <= 24:
        arr = _vecinos(ren, pymupdf.Rect(f["x0"], f["ws"][0][0].y0, f["x1"], f["ws"][0][0].y1))[0]
        if arr:
            det += _t("mas_arriba") % _esc(_corto(arr, 160))
    return det


def _dice_cruz(punto, caja, pal, can, fil, ren, cas):
    """Una X tacha si está hecha sobre el texto y elige si está en una casilla."""
    c = _casilla_en(punto, caja, cas)
    if c is not None:
        return _t("cruz_casilla") % (_t("en_casilla") + _donde(((c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2),
                                                              fil, ren, caja, cas, True))
    debajo = [(wr, t) for wr, t in pal if _comun(wr, caja) > 0.3 * wr.width * wr.height
              and caja.x0 - 2 <= (wr.x0 + wr.x1) / 2 <= caja.x1 + 2
              and caja.y0 <= sum(_letras(wr)) / 2 <= caja.y1]
    # La X tiene que cortarse sobre lo escrito y no en el margen.
    if not debajo or not (min(w[0].x0 for w in debajo) - 1 <= punto[0] <= max(w[0].x1 for w in debajo) + 1):
        return _t("cruz_lado") % _donde(punto, fil, ren, caja, cas)
    if sum(len(t) for _, t in debajo) < 4:
        return _t("cruz_corta") % (_esc(_citar(debajo, can)), _donde(punto, fil, ren, caja, cas))
    return _t("cruz") % _esc(_corto(_citar(debajo, can))) + _contexto(debajo, fil, ren)


def _dice_flecha(e, flecha, hoja, notas, rect_marca):
    cola, punta = flecha
    # Si sale de una nota, se dice de cuál: "sale de cerca de Córdoba"
    # confundía cuando la flecha arrancaba en la nota "Acá nací".
    def hasta(punto, mk):
        r = rect_marca(mk)
        return (max(r.x0 - punto[0], punto[0] - r.x1, 0) ** 2 + max(r.y0 - punto[1], punto[1] - r.y1, 0) ** 2) ** 0.5

    # La nota a la que llega: si la punta la toca, manda sobre el texto que quede cerca.
    destino = min((mk for mk in notas if hasta(punta, mk) < 14 and hasta(punta, mk) <= hasta(cola, mk)),
                  key=lambda mk: hasta(punta, mk), default=None)
    nota = min((mk for mk in notas if mk is not destino and hasta(cola, mk) < 20),
               key=lambda mk: hasta(cola, mk), default=None)
    e["nota_origen"] = nota
    desde = (_t("de_la_nota") % _esc(_limpio(nota["texto"]))) if nota else _de_donde(cola, e["pal"], hoja)
    hacia = _apunta(e["fil"], cola, punta)
    if destino is not None and (_cerca_quien(e["pal"], punta, 3) is None or hasta(punta, destino) <= 1):
        e["nota_destino"] = destino
        return _t("a_la_nota") % (desde, _esc(_corto(_limpio(destino["texto"]), 200)))
    if not hacia:
        return _t("flecha") % (desde, _t("sin_texto") % _zona(pymupdf.Rect(punta, punta), hoja))
    if len(hacia) > 1:
        return _t("apunta_duda") % ((desde,) + tuple(_esc(_corto(_dice(h[2]), 200)) for h in hacia))
    _p, palabra, tramo = hacia[0]
    det = _t("flecha") % (desde, _esc(palabra))
    entero = _dice(tramo)
    return det + (_t("en_renglon") % _esc(_corto(entero, 200)) if entero != palabra else "")


def _solo_encima(texto, e, rect):
    """De un renglón con varias opciones, las que la nota tiene justo encima (o
    debajo): decir el renglón entero no aclaraba de cuál hablaba."""
    f = next((f for f in e["fil"] if len(f["tramos"]) > 1
              and " ".join(t for _, t in f["ws"]) == texto), None)
    suyos = [tr for tr in f["tramos"] if tr[0][0].x0 < rect.x1 and tr[-1][0].x1 > rect.x0] if f else []
    return " ".join(_dice(tr) for tr in suyos) or texto


def _vecinos_de_nota(e, rect):
    arr, alt, aba = _altura_de_nota(e, rect)
    return _solo_encima(arr, e, rect), alt, _solo_encima(aba, e, rect)


def _altura_de_nota(e, rect):
    """Como _vecinos, pero para una nota de un renglón "a su misma altura" es el
    texto que tiene al lado y no también los que apenas roza."""
    arr, alt, aba = _vecinos(e["ren"], rect)
    if rect.height < 40 and alt:
        u = _ubicar((rect.x0, (rect.y0 + rect.y1) / 2.0), e["fil"])
        if u and not u["renglones"]:
            fila = u["fila"]
            y0, y1 = fila["ws"][0][0].y0, fila["ws"][0][0].y1
            suyos = [r for r in e["ren"] if r[3] < max(rect.x1, fila["x1"]) and r[4] > min(rect.x0, fila["x0"])]
            antes = [r for r in suyos if (r[0] + r[1]) / 2 < y0 + 1]
            luego = [r for r in suyos if (r[0] + r[1]) / 2 > y1 - 1]
            return (antes[-1][2] if antes else "", " ".join(t for _, t in fila["ws"]),
                    luego[0][2] if luego else "")
    return arr, alt, aba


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
        j = numero.get(id(e.get("nota_destino"))) if e.get("nota_destino") else None
        if j:
            entradas[j - 1]["det"] += _t("llega_flecha") % i
            con_flecha.add(j)
    for i, e in enumerate(entradas, 1):
        if e["clase"] != "nota" or i in con_flecha or (e["mk"].get("ancla") or {}).get("cita") \
                or e["mk"].get("ref"):
            continue
        cerca = e["rect"] + (-14, -14, 14, 14)
        medio = (e["rect"].y0 + e["rect"].y1) / 2.0
        juntas = sorted((abs((o["rect"].y0 + o["rect"].y1) / 2.0 - medio), k)
                        for k, o in enumerate(entradas, 1) if o["clase"] != "nota"
                        and o["pagina"] == e["pagina"] and cerca.intersects(o["rect"]))
        # Entre dos marcas igual de cerca no se elige: se diría la que no es.
        if juntas and (len(juntas) == 1 or juntas[1][0] - juntas[0][0] > 6):
            e["det"] += _t("al_lado") % juntas[0][1]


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


# La hoja-guía se arma con letras comunes: un emoji llegaba como un signo sin
# sentido, y un pulgar para arriba y uno para abajo salían iguales.
_RARAS = re.compile("[\U00010000-\U0010ffff\ufe0f\u200d]+")
_EMOJIS = {
    "\U0001F44D": ("pulgar arriba", "thumbs up"), "\U0001F44E": ("pulgar abajo", "thumbs down"),
    "\U0001F44C": ("OK con la mano", "OK hand"), "\U0001F44F": ("aplausos", "clapping"),
    "\U0001F64F": ("manos juntas", "folded hands"), "\U0001F4AA": ("fuerza", "flexed arm"),
    "\U0001F44B": ("saludo con la mano", "waving hand"), "\U0001F449": ("dedo a la derecha", "pointing right"),
    "\U0001F448": ("dedo a la izquierda", "pointing left"), "\U0001F446": ("dedo arriba", "pointing up"),
    "\U0001F447": ("dedo abajo", "pointing down"), "\U0001F600": ("cara feliz", "happy face"),
    "\U0001F603": ("cara feliz", "happy face"), "\U0001F604": ("cara feliz", "happy face"),
    "\U0001F60A": ("cara contenta", "smiling face"), "\U0001F642": ("sonrisa leve", "slight smile"),
    "\U0001F602": ("llorando de risa", "tears of joy"), "\U0001F923": ("muerto de risa", "rolling with laughter"),
    "\U0001F60D": ("cara enamorada", "heart eyes"), "\U0001F914": ("pensando", "thinking face"),
    "\U0001F610": ("cara neutra", "neutral face"), "\U0001F615": ("cara de duda", "confused face"),
    "\U0001F622": ("cara triste", "crying face"), "\U0001F62D": ("llorando", "crying loudly"),
    "\U0001F620": ("cara enojada", "angry face"), "\U0001F621": ("cara muy enojada", "very angry face"),
    "\U0001F631": ("cara de susto", "scared face"), "\U0001F525": ("fuego", "fire"),
    "\U0001F389": ("festejo", "party"), "\U0001F4A1": ("idea", "idea"), "\U0001F680": ("cohete", "rocket"),
    "\U0001F494": ("corazón roto", "broken heart"), "\U0001F6AB": ("prohibido", "prohibited"),
    "\U0001F534": ("círculo rojo", "red circle"), "\U0001F7E2": ("círculo verde", "green circle"),
    "\U0001F7E1": ("círculo amarillo", "yellow circle"), "\U0001F440": ("ojos", "eyes")}


def _con_letras(raras):
    """Los signos que la hoja-guía no puede escribir, dichos con palabras."""
    raras = raras.group()
    salida = ""
    for c in raras:
        if ord(c) < 0x10000 or 0x1F3FB <= ord(c) <= 0x1F3FF:
            continue                        # el tono de piel y las uniones
        comun = unicodedata.normalize("NFKC", c)
        if all(ord(x) < 0x10000 for x in comun):
            salida += _esc(comun)           # letras de fantasía: la letra común
        elif c in _EMOJIS:
            salida += " [%s] " % _EMOJIS[c][idiomas.idioma_actual() == "en"]
        else:
            salida += " [%s] " % (unicodedata.name(c, "").lower() or _t("signo"))
    return salida.strip() if salida.isspace() else salida.replace("  ", " ")


def _sin_huecos(html):
    return re.sub(r'(?<=[">\s]) (?=\[)|(?<=\]) (?=[\s"<.,;:!?])', "", html)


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
    if _RARAS.search(html):
        html = _sin_huecos(_RARAS.sub(_con_letras, html))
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
    # Ocupó más: se rehace con la numeración justa. Al pasar de "hoja 9" a "hoja 10"
    # puede ocupar otra más: se repite hasta que coincide.
    vistas = {1}
    while extra.page_count != guias:
        guias = extra.page_count if extra.page_count not in vistas else max(vistas) + 1
        vistas.add(guias)
        extra = _guia_pdf(entradas, guias, ancho, alto)
        while guias > max(vistas - {guias}) and extra.page_count < guias:
            extra.new_page(width=ancho, height=alto)    # iba y venía: sobra lugar al final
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
