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

def _archivo_borrador(ruta):
    nombre = hashlib.sha1(_clave(ruta).encode("utf-8", "replace")).hexdigest()[:20]
    return os.path.join(_carpeta(), "borradores", nombre + ".json")


def guardar_borrador(ruta, marcas):
    if not ACTIVA:
        return
    try:
        tamano = os.path.getsize(ruta)
    except OSError:
        return
    _escribir(_archivo_borrador(ruta), {
        "ruta": _clave(ruta), "tamano": tamano,
        "marcas": {str(p): l for p, l in marcas.items() if l}})


def leer_borrador(ruta):
    """Las marcas sin guardar que quedaron de este PDF, o None.

    Si el archivo cambió de tamaño es otro documento (o ya se guardó): las
    marcas caerían en cualquier lado, así que no se ofrecen.
    """
    if not ACTIVA:
        return None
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
    try:
        os.remove(_archivo_borrador(ruta))
    except OSError:
        pass
