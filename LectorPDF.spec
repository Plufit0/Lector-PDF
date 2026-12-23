# -*- mode: python ; coding: utf-8 -*-
# LectorPDF.spec — receta de PyInstaller para armar LectorPDF.exe.
#
# Se usa con armar_exe.ps1 (no a mano). Sale UN solo .exe con todo adentro:
# Python, PyMuPDF, Pillow, Tk y el OCR (tessdata/ con español e inglés). Quien
# lo baja de GitHub hace doble clic y listo, sin instalar nada (decisión del
# Diseñador, 2026-10-04: el programa no le pide pasos extra a nadie).
#
# Los archivos de datos quedan en la raíz de sys._MEIPASS, que es donde los
# buscan lector.pyw (mano.cur, lector.ico) y ocr.py (tessdata/).

import os
import re
import sys
from importlib import metadata


def versiones_distintas(carpeta):
    """Lo instalado que no es lo de requisitos-exe.txt. Armar con otras versiones
    da un .exe que nadie probó, así que en ese caso no se arma."""
    mal = [] if sys.version_info[:2] == (3, 11) else ["Python %d.%d (va 3.11)" % sys.version_info[:2]]
    for archivo in ("requisitos.txt", "requisitos-exe.txt"):
        with open(os.path.join(carpeta, archivo), encoding="utf-8") as f:
            for nombre, va in re.findall(r"^([\w.-]+)==(\S+)", f.read(), re.M):
                try:
                    hay = metadata.version(nombre)
                except metadata.PackageNotFoundError:
                    hay = "no instalado"
                if hay != va:
                    mal.append("%s %s (va %s)" % (nombre, hay, va))
    return mal


_mal = versiones_distintas(SPECPATH)
if _mal:
    raise SystemExit("No se arma: python -m pip install -r requisitos-exe.txt\n  " + "\n  ".join(_mal))

a = Analysis(
    ['lector.pyw'],
    pathex=[],
    binaries=[],
    datas=[
        ('mano.cur', '.'),
        ('lector.ico', '.'),
        ('tessdata/eng.traineddata', 'tessdata'),
        ('tessdata/spa.traineddata', 'tessdata'),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Nada de esto lo usa el programa: sacarlo achica el .exe.
    excludes=['numpy', 'unittest', 'pydoc', 'test'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='LectorPDF',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # Sin UPX: comprimir el .exe hace que más antivirus lo marquen por error.
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon='lector.ico',
)
