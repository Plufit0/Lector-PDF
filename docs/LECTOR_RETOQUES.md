# Lector retoques

Lo que quedaba de la revisión crítica y una búsqueda nueva de errores. Cada error
se reprodujo antes de arreglarlo y quedó con su prueba en `autotest.py` (los
nuevos, en las secciones 33 y 34).

## Pendientes de la revisión

- Un tachado sobre la línea de base: la guía dice que no sabe si tacha o subraya. Dos marcas muy pegadas ya son dos.
- README: arriba dice "Windows de 64 bits" y "no usa internet, nada sale de tu PC", en los dos idiomas.
- Inglés: el aviso de guardado incompleto y la fecha ya estaban resueltos; se agregó su prueba. Había otros dos avisos en español, corregidos.
- Carpeta vacía o filtro sin resultados: el botón azul cambia de carpeta o quita el filtro.
- Dibujo elegido: solo el recuadro punteado.
- Versiones fijas para armar el `.exe` (con otras no se arma) y `main` se prueba. Ayuda F1 con barra.

## Búsqueda nueva: lo que le llega a la IA

- Escaneo torcido unos grados: los subrayados salían como tachados y las tildes nombraban otra opción. Ahora se mide la inclinación y la línea de cada renglón (`ocr.asentar`).
- Un tachado al lado de una flecha o de una raya del mismo color ya no se pierde.
- Una flecha hacia una nota apunta a la nota, no al texto que quedó cerca.
- Una raya entre dos columnas es de la que tiene pegada. Si cruza el párrafo, lo dice.
- Dos líneas de unir que se cruzan no son una X. Una T, una i o un ! a mano no son flechas.
- En una tabla se nombra el título de la columna; en un calendario, el día.
- Números o letras a mano en renglones seguidos son marcas separadas.
- Una marca sobre una captura pegada avisa que es una imagen. Los emojis se escriben con palabras. El número de hoja ya no se corre.
- `leer_devolucion.py` ya no suma las opciones vecinas.

## Búsqueda nueva: la ventana

- El segundo de dos trazos rápidos desde el mismo punto se perdía.
- Cambiar de hoja con el botón apretado llevaba el trazo a la otra hoja.
- Cambiar el tamaño de la ventana cerraba la nota a medio escribir.
- Con las marcas ocultas, Ctrl+A y Supr las borraban.
- Mover con la flecha apretada vaciaba Deshacer; ahora es un solo paso.
- Buscar o abrir otro PDF mientras se lee un escaneo dejaba la ventana dura varios segundos.
- Dos ventanas con el mismo PDF: cerrar una borraba el borrador de la otra. Si se desconecta el disco, el borrador se sigue escribiendo.
- El cartel de guardado sale en el monitor de la ventana. Dos clics en el título de una columna no abren un PDF.
- Si el archivo se rompe mientras está abierto, avisa y no manda marcas a otra hoja.

## No empeoró

Marcas al azar de `prueba_marcas.py`: 10.000 sueltas y 3.600 combinadas.

| | Bien | Dudosa (la guía lo dice) | Sentido equivocado |
|---|---|---|---|
| Una marca por hoja | 97,0 % | 3,0 % | 0 |
| Varias por hoja | 95,2 % | 4,8 % | 0 |

## Queda sin tocar

Son del guardado, que en esta tanda no se tocaba:

- Con algunos PDF dañados, Guardar dice que salió bien y la copia queda sin hojas ni marcas, y el borrador se borra. Es raro (unos 20 de 6.500 archivos dañados al azar), pero se pierde el trabajo. Falta controlar en `anotaciones.guardar` cuántas hojas quedaron antes de reemplazar la copia.
- Si el original ya no está (pendrive, red), "Guardar como" tampoco anda, aunque el cartel lo aconseja. Las marcas quedan en el borrador.

Vistos sin prueba propia, menores:

- El tamaño de letra escrito en el panel se pierde si después se hace clic en otra nota.
- "Página" no muestra entera una hoja gigante.
- Sin maximizar, la ventana no entra en una pantalla de 1366x768.
- En Windows, un archivo con fecha anterior a 1970 podría cortar la lista de la carpeta.
- Una "O" escrita a mano muy grande encima del texto se lee como un círculo.

ESTADO: TERMINADA
