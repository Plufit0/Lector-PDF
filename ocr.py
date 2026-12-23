# -*- coding: utf-8 -*-
"""
ocr.py — las palabras de una hoja, aunque la hoja sea una foto o un escaneo.

Lo usan la hoja-guía (guia.palabras_de), el visor (elegir y resaltar texto) y
leer_devolucion.py. Todos piden las palabras por acá y no con get_text directo.

DECISIONES DE DISENO:

1. Por qué existe (2026-10-04): se marcó un PDF de imágenes escaneadas y la
   hoja-guía salió con las citas vacías, porque una foto no trae texto adentro.
   La IA que recibió la devolución no entendió a qué apuntaba cada marca.

2. Automático y sin pasos extra: el usuario NUNCA tiene que pasar el PDF por un
   OCR aparte ni instalar nada (regla del Diseñador: el programa es simple).
   El lector de texto (Tesseract) ya viene dentro de PyMuPDF; acá solo se le
   da la carpeta tessdata/ con el español y el inglés, que viaja con el
   programa (y dentro del .exe).

3. Solo se lee con OCR una hoja que lo necesita (ver _necesita_ocr). Una hoja
   con texto real se lee como siempre: el texto original es exacto y el OCR no.
   Hay tres casos (los dos últimos, dic-2026):
   - casi sin texto propio y con imágenes: un escaneo común;
   - toda imagen y con pocas palabras propias: un escaneo al que la aplicación
     del celular o la impresora le agregó un pie ("Escaneado con...", un número
     de folio). Antes esas palabritas alcanzaban para creer que ya tenía texto;
   - texto ilegible: hay PDF cuyas letras se ven bien pero por dentro son
     símbolos sin sentido. Para la IA era basura; ahora se lee de la imagen.

4. Lo leído se guarda en memoria por archivo, versión del archivo y hoja: el
   visor lo pide al elegir texto y la guía al guardar, y no se lee dos veces. La
   versión (fecha y tamaño) importa: si se vuelve a escanear con el mismo nombre,
   no se puede contestar con el texto viejo.

5. Si algo falla (falta tessdata, imagen rara), devuelve lo que haya sin OCR:
   leer el PDF nunca se rompe por esto.

6. LAS COORDENADAS SON LAS QUE SE VEN (dic-2026). PyMuPDF da las palabras en el
   espacio de la hoja sin girar; las marcas del programa están en el espacio
   visible. En una hoja girada (casi todo escaneo de celular) no coincidían:
   elegir texto, resaltar y la hoja-guía apuntaban a cualquier lado. Se convierte
   acá, una sola vez, para todos. Y el OCR se hace sobre la hoja tal como se ve.
"""

import math
import os
import re
import struct
import sys
import unicodedata

import pymupdf

# En el .exe (PyInstaller) los archivos del programa están en sys._MEIPASS.
_BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
TESSDATA = os.path.join(_BASE, "tessdata")
IDIOMAS = "spa+eng"
DPI = 300                # lo que recomienda Tesseract para escaneos
MAX_PIXELES = 30e6       # una hoja enorme (un plano) se lee con menos detalle, no se cuelga
MIN_PALABRAS = 3         # menos que esto = hoja sin texto propio (ej. un número de página)
MIN_IMAGEN = 0.3         # las imágenes tienen que tapar al menos 30% de la hoja
POCAS_PALABRAS = 25      # hasta acá puede ser solo el pie que agregó el escáner...
CASI_TODA_IMAGEN = 0.7   # ...si además la hoja es prácticamente una foto
MAX_ILEGIBLE = 0.3       # más que esto de símbolos sin sentido = texto ilegible

_cache = {}
_asentadas = {}          # lo mismo para asentar()


def _cubierto(pagina):
    """Qué parte de la hoja (0 a 1) está tapada por imágenes."""
    area = abs(pagina.rect) or 1.0
    tapado = 0.0
    try:
        for info in pagina.get_image_info():
            r = (pymupdf.Rect(info["bbox"]) * pagina.rotation_matrix).normalize() & pagina.rect
            if not r.is_empty:
                tapado += abs(r)
    except Exception:
        return 0.0
    return min(1.0, tapado / area)


def _ilegible(palabras_):
    """True si las letras son, en buena parte, símbolos sin significado."""
    letras = "".join(w[4] for w in palabras_)
    if len(letras) < 12:
        return False
    malas = sum(1 for c in letras
                if c == "\ufffd" or unicodedata.category(c) in ("Co", "Cc", "Cn"))
    return malas > MAX_ILEGIBLE * len(letras)


def _propias(pagina):
    """Las palabras que el PDF trae escritas, en coordenadas visibles."""
    ws = pagina.get_text("words")
    if not pagina.rotation:
        return ws
    m = pagina.rotation_matrix
    return [tuple((pymupdf.Rect(w[:4]) * m).normalize()) + tuple(w[4:]) for w in ws]


def _necesita_ocr(pagina, propias):
    if not os.path.isdir(TESSDATA):
        return False
    if len(propias) >= POCAS_PALABRAS:
        return _ilegible(propias)
    cubierto = _cubierto(pagina)
    return (cubierto >= CASI_TODA_IMAGEN
            or (len(propias) < MIN_PALABRAS and cubierto >= MIN_IMAGEN)
            or _ilegible(propias))


def _clave(pagina):
    """Identifica la hoja en la memoria; None si no se puede (documento sin archivo)."""
    # xref y no número de hoja: al sacar la hoja-guía las hojas se renumeran.
    nombre = pagina.parent.name
    if not nombre:
        return None
    try:
        st = os.stat(nombre)
        return (nombre, st.st_mtime_ns, st.st_size, pagina.xref)
    except OSError:
        return None


def _leer_imagen(pagina):
    """Las palabras leídas con OCR de la hoja tal como se ve."""
    r = pagina.rect
    dpi = min(DPI, (MAX_PIXELES / max(1.0, r.width * r.height)) ** 0.5 * 72)
    pix = pagina.get_pixmap(dpi=int(dpi), alpha=False, annots=False)
    leido = pymupdf.open("pdf", pix.pdfocr_tobytes(language=IDIOMAS, tessdata=TESSDATA))
    try:
        hoja = leido[0]
        fx, fy = r.width / hoja.rect.width, r.height / hoja.rect.height
        return [(w[0] * fx, w[1] * fy, w[2] * fx, w[3] * fy) + tuple(w[4:])
                for w in hoja.get_text("words")]
    finally:
        leido.close()


def pendiente(pagina):
    """True si pedir las palabras de esta hoja va a tardar (hay que leer la imagen).

    El visor lo usa para no quedarse duro cuando solo se pasa el mouse por
    encima, y para avisar "Leyendo..." cuando de verdad hace falta.
    """
    clave = _clave(pagina)
    return not (clave and clave in _cache) and _necesita_ocr(pagina, _propias(pagina))


def sabidas(pagina):
    """Las palabras de la hoja si se saben sin leer la foto; si no, None. Es
    pendiente() y palabras() en una sola pasada: al buscar en 300 hojas, sacar el
    texto dos veces de cada una era la mitad de la espera."""
    clave = _clave(pagina)
    if clave and clave in _cache:
        return _cache[clave]
    propias = _propias(pagina)
    return None if _necesita_ocr(pagina, propias) else propias


def palabras(pagina):
    """Las palabras de la hoja como las da get_text("words"), con OCR si hace
    falta y siempre en las coordenadas que se ven."""
    clave = _clave(pagina)
    if clave and clave in _cache:
        return _cache[clave]
    propias = _propias(pagina)
    if not _necesita_ocr(pagina, propias):
        return propias
    leidas = propias
    try:
        ocr_ = _leer_imagen(pagina)
        # Si la imagen no dice bastante más que el texto propio (una diapositiva
        # con foto de fondo), queda el propio, que es exacto.
        if len(ocr_) >= len(propias) + MIN_PALABRAS or (ocr_ and (
                len(propias) < MIN_PALABRAS or _ilegible(propias))):
            leidas = ocr_
    except Exception:
        leidas = propias
    if clave:
        _cache[clave] = leidas
    return leidas


def de_imagen(pagina, palabras_):
    """True si esas palabras salieron de leer la imagen (y no del texto propio,
    que es exacto y no se filtra)."""
    propias = _propias(pagina)
    return _necesita_ocr(pagina, propias) and list(palabras_) != list(propias)


def girar(punto, centro, grados):
    """El punto de una hoja derecha, en la misma hoja ladeada esos grados (en
    contra de las agujas del reloj, como se ve)."""
    c, s = math.cos(math.radians(grados)), math.sin(math.radians(grados))
    x, y = punto[0] - centro[0], punto[1] - centro[1]
    return centro[0] + x * c + y * s, centro[1] - x * s + y * c


def _inclinacion(im):
    """Cuántos grados está ladeado el texto de una foto en blanco y negro (letras
    en blanco): derecho, los renglones y los huecos se separan mejor que nunca."""
    from PIL import Image
    chica = im.resize((500, max(1, round(500 * im.height / im.width))), Image.BOX)

    def nitidez(g):
        filas = list(chica.rotate(-g, Image.BILINEAR).convert("F")
                     .resize((1, chica.height), Image.BOX).tobytes())
        filas = struct.unpack("%df" % chica.height, bytes(filas))
        return sum((a - b) ** 2 for a, b in zip(filas, filas[1:]))

    mejor = max((g / 2.0 for g in range(-12, 13)), key=nitidez)
    mejor = max((mejor + g / 10.0 for g in range(-5, 6)), key=nitidez)
    return mejor if abs(mejor) >= 0.2 and nitidez(mejor) > 1.02 * nitidez(0) else 0.0


def asentar(pagina, palabras_):
    """Las palabras leídas de una foto con su lugar justo. El lector da a todas las
    de un renglón el mismo recuadro, el del renglón entero: en una hoja apenas
    torcida las de una punta quedaban corridas hasta el renglón de al lado, y la
    línea donde se apoyan las letras no se sabía nunca.

    Devuelve ([(recuadro, línea de apoyo o None)], grados que está ladeada)."""
    sin_datos = [(tuple(w[:4]), None) for w in palabras_], 0.0
    if not palabras_:
        return sin_datos
    clave = _clave(pagina)
    if clave and (clave, len(palabras_)) in _asentadas:
        return _asentadas[clave, len(palabras_)]
    try:
        from PIL import Image, ImageOps
        r = pagina.rect
        z = min(150 / 72.0, (MAX_PIXELES / 4 / max(1.0, r.width * r.height)) ** 0.5)
        pix = pagina.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False, annots=False,
                                colorspace=pymupdf.csGRAY)
        im = Image.frombuffer("L", (pix.width, pix.height), pix.samples, "raw", "L", pix.stride, 1)
        im = ImageOps.autocontrast(im, cutoff=1).point(lambda v: 255 if v < 140 else 0)
        grados = _inclinacion(im)
        centro = (r.width / 2.0, r.height / 2.0)
        derecha = im.rotate(-grados, Image.BILINEAR) if grados else im
        tan = math.tan(math.radians(grados))
        renglones = {}
        for w in palabras_:
            renglones.setdefault(tuple(w[5:7]), []).append(w)
        lugar = {}
        for ws in renglones.values():
            x0, x1 = min(w[0] for w in ws), max(w[2] for w in ws)
            y0, y1 = min(w[1] for w in ws), max(w[3] for w in ws)
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            alto = max(5.0, (y1 - y0) - (x1 - x0) * abs(tan))
            _x, medio = girar((cx, cy), centro, -grados)
            tinta = [0.0] * (2 * int(0.75 * alto * z) + 3)
            arriba = int(medio * z) - len(tinta) // 2
            for w in ws:
                a = girar((w[0], cy - (w[0] - cx) * tan), centro, -grados)[0]
                b = girar((w[2], cy - (w[2] - cx) * tan), centro, -grados)[0]
                tira = derecha.crop((int(a * z), arriba, max(int(a * z) + 1, int(b * z)), arriba + len(tinta)))
                fila = struct.unpack("%df" % len(tinta),
                                     tira.convert("F").resize((1, len(tinta)), Image.BOX).tobytes())
                tinta = [t + f * (b - a) for t, f in zip(tinta, fila)]
            # Donde más cae la tinta se apoyan las letras; donde más sube, terminan
            # las minúsculas.
            sube = [tinta[i + 1] - tinta[i - 1] for i in range(1, len(tinta) - 1)]
            mitad = len(sube) // 2
            k_base = min(range(mitad - int(0.1 * alto * z), len(sube)), key=lambda i: sube[i])
            k_alto = max(range(0, k_base), key=lambda i: sube[i])
            base, cuerpo = (arriba + k_base + 1.5) / z, (k_base - k_alto) / z
            if not 0.25 * alto <= cuerpo <= 1.1 * alto:
                base, cuerpo = medio + 0.28 * alto, 0.5 * alto
            for w in ws:
                x = (w[0] + w[2]) / 2.0
                xd = girar((x, cy - (x - cx) * tan), centro, -grados)[0]
                xv, yb = girar((xd, base), centro, grados)
                medio_ancho = (w[2] - w[0]) / 2.0
                lugar[id(w)] = ((xv - medio_ancho, yb - 1.5 * cuerpo, xv + medio_ancho, yb + 0.45 * cuerpo), yb)
        salida = [lugar[id(w)] for w in palabras_], grados
    except Exception:
        return sin_datos
    if clave:
        _asentadas[clave, len(palabras_)] = salida
    return salida


_CORTAS = set("a e o y u al de el en es la le lo me mi no se si su te tu un ya "
              "an as at be by he in is it my of on or to up we".split())


def _creible(palabra):
    """True si una palabra leida de una foto parece escrita de verdad."""
    p = palabra.strip(".,;:!?¡¿()[]{}\"'«»“”‘’…-—–*·/|_=+<>°ºª$%#&€")
    if not p:
        return False
    if any(c.isdigit() for c in p):
        return True
    if not p.replace("-", "").replace("'", "").isalpha():
        return False
    if len(p) <= 2:
        return p.lower() in _CORTAS
    return (bool(re.search("[aeiouyáéíóúü]", p, re.I)) and not re.search(r"(.)\1\1", p, re.I)
            and not re.search("[aeoáéó]{3}", p, re.I)
            and (p.islower() or p.isupper() or p.istitle()))


def sin_basura(palabras_):
    """Saca los renglones que el lector "leyo" en un dibujo o una foto: la guia
    los citaba como texto del documento ("ie eae eeeeoe E eeee") y la IA creia
    que decia eso. Un renglon queda si mas de la mitad parece escrito de verdad."""
    renglones = {}
    for w in palabras_:
        renglones.setdefault(tuple(w[5:7]), []).append(w[4])
    buenos = set()
    for k, ws in renglones.items():
        ws = [w for w in ws if any(c.isalnum() for c in w)]    # un "$" suelto no cuenta
        renglones[k] = ws
        ok = [w for w in ws if _creible(w)]
        if 2 * len(ok) >= len(ws) and any(len(w) >= 3 for w in ok):
            buenos.add(k)
    # En una foto casi todo es inventado: ahi un renglon de una o dos "palabras"
    # que salieron con forma de palabra tampoco vale.
    if sum(len(renglones[k]) for k in buenos) < 0.5 * sum(map(len, renglones.values())):
        buenos = {k for k in buenos
                  if sum(1 for w in renglones[k] if len(w) >= 4 and _creible(w)) >= 3
                  and 4 * sum(map(_creible, renglones[k])) >= 3 * len(renglones[k])}
    return [w for w in palabras_ if tuple(w[5:7]) in buenos]


# ---------------------------------------------------------------- buscar ----

def sin_tildes(texto):
    """Para comparar: minúsculas, sin tildes y con espacios simples."""
    if texto and texto.isascii():       # casi todas las palabras: no hay tildes que sacar
        return " ".join(texto.split()).casefold()
    plano = unicodedata.normalize("NFKD", (texto or "").replace("\u200b", ""))
    return re.sub(r"\s+", " ", "".join(
        c for c in plano if not unicodedata.combining(c))).casefold().strip()


def buscar(palabras_, texto):
    """Dónde aparece 'texto' entre las palabras de una hoja.

    Devuelve [(inicio, fin), ...], índices de la lista de palabras (fin
    incluido). No distingue mayúsculas ni tildes ("pagina" encuentra "página") y
    una frase partida entre dos renglones es UN resultado. Sirve igual para el
    texto propio y para el leído de una foto.
    """
    q = sin_tildes(texto)
    if not q:
        return []
    inicios, junto = [], ""
    for k, w in enumerate(palabras_):
        inicios.append(len(junto))
        palabra = sin_tildes(w[4])
        # Una palabra cortada con guion al final del renglon ("docu-" / "mento")
        # se busca entera, como la busca cualquier lector de PDF.
        cortada = (len(palabra) > 1 and palabra[-1] in "-\u00ad" and k + 1 < len(palabras_)
                   and palabras_[k + 1][5:7] != w[5:7])
        junto += palabra[:-1] if cortada else palabra + " "
    salida, desde = [], 0
    import bisect
    while True:
        k = junto.find(q, desde)
        if k < 0:
            return salida
        par = (bisect.bisect_right(inicios, k) - 1,
               bisect.bisect_right(inicios, k + len(q) - 1) - 1)
        if not salida or salida[-1] != par:
            salida.append(par)
        desde = k + len(q)
