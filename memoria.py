# -*- coding: utf-8 -*-
"""
memoria.py — lo que el programa recuerda entre una sesión y otra.

  - En qué página se dejó cada PDF, para seguir ahí al reabrirlo.
  - Un borrador de las marcas sin guardar: si se corta la luz o el programa se
    cierra mal, al volver a abrir ese PDF se ofrecen recuperar.

DECISIONES DE DISENO:

1. Todo vive en la carpeta de datos del usuario (%LOCALAPPDATA%\\LectorPDF),
   nunca junto al programa ni junto al PDF, y no sale de la PC.
2. ACTIVA solo la prende main(): el autotest no pasa por ahí, así que nunca
   toca lo que el usuario tiene recordado.
3. Nada de esto puede romper el programa: si un archivo está dañado o no se
   puede escribir, se sigue como si no hubiera nada recordado.
"""

import hashlib
import json
import os

import errores

ACTIVA = False
MAX_POSICIONES = 300


def _carpeta():
    return errores.carpeta_datos()


def _clave(ruta):
    return os.path.normcase(os.path.abspath(ruta))


def _leer(archivo):
    try:
        with open(archivo, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _escribir(archivo, datos):
    """Primero a un temporal y después el cambio de nombre: un corte de luz a
    mitad de camino no deja el archivo por la mitad."""
    try:
        os.makedirs(os.path.dirname(archivo), exist_ok=True)
        with open(archivo + ".tmp", "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, default=list)
            f.flush()
            os.fsync(f.fileno())    # sin esto, tras un corte de luz queda vacío
        os.replace(archivo + ".tmp", archivo)
    except (OSError, ValueError, TypeError):
        pass


# ------------------------------------------------------- página de lectura ----

def _archivo_posiciones():
    return os.path.join(_carpeta(), "posiciones.json")


def posicion(ruta):
    """Página (desde 0) en la que quedó este PDF; 0 si no se sabe."""
    if not ACTIVA:
        return 0
    datos = _leer(_archivo_posiciones())
    pno = datos.get(_clave(ruta), 0) if isinstance(datos, dict) else 0
    return pno if isinstance(pno, int) and pno > 0 else 0


def recordar_posicion(ruta, pno):
    if not ACTIVA:
        return
    datos = _leer(_archivo_posiciones())
    datos = datos if isinstance(datos, dict) else {}
    antes = datos.pop(_clave(ruta), 0)      # se vuelve a poner al final: el más reciente
    if pno > 0:
        datos[_clave(ruta)] = pno
    elif not antes:
        return
    for vieja in list(datos)[:-MAX_POSICIONES]:
        del datos[vieja]
    _escribir(_archivo_posiciones(), datos)


# ------------------------------------------------ marcas todavía sin guardar --

#
# El mismo PDF puede estar abierto en dos ventanas del programa. Cada una tiene su
# lugar (el borrador 1, el 2...) y lo deja tomado mientras vive, con un archivo
# trabado que el sistema suelta solo si el programa se corta. Sin esto, la segunda
# ventana ofrecía recuperar lo que la primera estaba escribiendo y, al cerrarse, se
# lo borraba.

LUGARES = 6
_tomados = {}           # clave -> (número de lugar, archivo trabado o None)
_tamanos = {}           # clave -> último tamaño conocido del PDF


def _nombre_borrador(clave, lugar):
    nombre = hashlib.sha1(clave.encode("utf-8", "replace")).hexdigest()[:20]
    return os.path.join(_carpeta(), "borradores", nombre + ("" if lugar == 1 else "-%d" % lugar))


def _trabar(archivo):
    """El archivo abierto y trabado; False si lo tiene otra ventana."""
    os.makedirs(os.path.dirname(archivo), exist_ok=True)
    f = open(archivo, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return False


def _lugar(clave):
    """El lugar de esta ventana para ese PDF: el que tenga un borrador que quedó de un
    corte o, si no, el primero libre."""
    if clave not in _tomados:
        libres = []
        for k in range(1, LUGARES + 1):
            try:
                f = _trabar(_nombre_borrador(clave, k) + ".uso")
            except OSError:
                f = None            # no se puede escribir ahí: se sigue como si nada
            if f is not False:
                libres.append((k, f))
        libres.sort(key=lambda l: not os.path.exists(_nombre_borrador(clave, l[0]) + ".json"))
        _tomados[clave] = libres[0] if libres else (LUGARES + 1, None)
        for k, f in libres[1:]:
            _destrabar(_nombre_borrador(clave, k) + ".uso", f)
    return _tomados[clave][0]


def _destrabar(archivo, f):
    if f:
        f.close()
        try:
            os.remove(archivo)
        except OSError:
            pass


def soltar():
    """Al cerrar un PDF: sus lugares quedan libres para otra ventana."""
    for clave, (k, f) in _tomados.items():
        _destrabar(_nombre_borrador(clave, k) + ".uso", f)
    _tomados.clear()


def _archivo_borrador(ruta):
    clave = _clave(ruta)
    return _nombre_borrador(clave, _lugar(clave)) + ".json"


def guardar_borrador(ruta, marcas, copia=None):
    """copia: la devolución que ya se guardó de este PDF, si hay. El borrador se
    deja para los dos: después de un corte se puede reabrir cualquiera, y lo
    natural es reabrir la copia."""
    if not ACTIVA:
        return
    rutas = {_clave(r): r for r in (ruta, copia) if r}
    for clave, r in rutas.items():
        try:
            tamano = _tamanos[clave] = os.path.getsize(r)
        except OSError:
            # Se sacó el pendrive o se cayó la red: se sigue escribiendo igual, con el
            # tamaño que tenía. Es justo cuando más falta hace.
            if clave not in _tamanos:
                continue
            tamano = _tamanos[clave]
        _escribir(_archivo_borrador(r), {
            "ruta": clave, "tamano": tamano, "juntos": list(rutas),
            "marcas": {str(p): l for p, l in marcas.items() if l}})


def leer_borrador(ruta):
    """Las marcas sin guardar que quedaron de este PDF, o None.

    Si el archivo cambió de tamaño es otro documento (o ya se guardó): las
    marcas caerían en cualquier lado, así que no se ofrecen.
    """
    if not ACTIVA:
        return None
    try:
        _tamanos[_clave(ruta)] = os.path.getsize(ruta)
    except OSError:
        pass
    datos = _leer(_archivo_borrador(ruta))
    try:
        if datos["ruta"] != _clave(ruta) or datos["tamano"] != os.path.getsize(ruta):
            return None
        marcas = {int(p): l for p, l in datos["marcas"].items()}
        for lista in marcas.values():
            for mk in lista:
                mk["color"] = tuple(mk["color"])
        return marcas
    except (TypeError, KeyError, ValueError, AttributeError, OSError):
        return None


def borrar_borrador(ruta):
    if not ACTIVA:
        return
    datos = _leer(_archivo_borrador(ruta))
    juntos = datos.get("juntos") if isinstance(datos, dict) else None
    for r in [ruta] + (juntos if isinstance(juntos, list) else []):
        try:
            os.remove(_archivo_borrador(str(r)))
        except OSError:
            pass
