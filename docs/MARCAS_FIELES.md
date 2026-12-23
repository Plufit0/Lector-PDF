# Marcas fieles

Lo que se marca le llega a la IA como se quiso decir. Ante la duda, la hoja-guía
dice "dibujado encima de" y nombra el texto.

## Qué cambió en la hoja-guía

- Un círculo alrededor de un renglón es un círculo; el tachado de ida y vuelta sigue siendo tachado.
- Un subrayado pegado a las letras es un subrayado, y un tachado bajo, un tachado. Si no se distingue, lo dice.
- Una tilde o una X en una casilla (dibujada, escrita o de formulario) dice qué opción está a su misma altura. Las de renglones vecinos no se juntan.
- La flecha dice a qué apunta, o entre qué dos opciones duda.

## Qué cambió en el programa

- Dos notas en renglones vecinos son dos notas, y cada una queda a la altura del clic.
- "Copiar archivo" guarda antes lo que falte, y avisa si no pudo.
- Una foto o una página web con nombre `.pdf` da un aviso; antes cerraba el programa.
- La rueda no cierra la nota abierta. Un temblor al hacer clic no corre la marca.
- Las respuestas de otra persona a una marca se conservan. Si otro programa cambió la copia, pregunta antes de guardar encima.
- "Guardar como" no pisa ningún PDF que no sea una copia con marcas.
- Al volver a la lista queda elegida la copia guardada.
- La primera vez abre en el idioma de Windows. La ayuda muestra la versión y dónde avisar un error.

## Cuánto mejoró

`prueba_marcas.py` hace marcas al azar, con temblor de mano, sobre hojas con
opciones A, B y C. Las mismas marcas en las dos versiones:

| | Bien antes | Bien ahora | Sentido equivocado antes | Sentido equivocado ahora |
|---|---|---|---|---|
| Una marca por hoja (4.800) | 66,6 % | 96,8 % | 15,8 % | 0,03 % |
| Varias marcas por hoja (1.600) | 27,3 % | 95,8 % | 45,1 % | 0,12 % |
| Lector que solo ve la hoja-guía (90) | 66,7 % | 97,8 % | 6,7 % | 0 % |

El resto son dudas que la guía declara. "Bien" es acertar la opción y el gesto.

Lo que queda: 1 tachado hecho justo sobre la línea de base, que la guía llama
subrayado, y 2 hojas en que dos marcas muy pegadas se leen como una sola.

ESTADO: TERMINADA
