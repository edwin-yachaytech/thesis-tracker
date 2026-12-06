# Plan de evaluación de usabilidad

Meta del proyecto: usabilidad promedio de 4 sobre 5. SUS se calcula de 0 a 100, así que propongo tomar 75 como
equivalente aproximado (confírmalo con tu tutor), y que las tareas se completen sin ayuda. Es una evaluación pequeña: sirve para encontrar problemas de uso, no para generalizar.

## Participantes

Un tutor y dos estudiantes (como en la proposal). Si hay más voluntarios, mejor.

## Preparación

1. Ejecuta `python -m app.seed_demo --reset` para partir de datos conocidos.
2. Crea una cuenta nueva para cada participante, o préstale la de demostración que corresponda.
3. Graba la pantalla (con permiso) o toma nota del tiempo de cada tarea con un cronómetro.
4. Diles que evalúas el sistema y no a ellos, y que pueden pensar en voz alta.

## Tareas

No expliques cómo se hacen. Marca si la completó **sin ayuda**, **con ayuda** o **no la completó**, el tiempo y los errores.

**Estudiante**

| # | Tarea | Se considera lograda cuando… |
| --- | --- | --- |
| E1 | Crear su cuenta y su proyecto de titulación | Ve la pantalla del proyecto con su título |
| E2 | Invitar a su tutor por correo | Ve «Invitaste a …» con el estado Pendiente |
| E3 | Encontrar el enlace de la invitación para enviarlo por otro medio | Copia el enlace |
| E4 | Entregar el primer hito con un enlace a un documento | El hito pasa a «En revisión» |
| E5 | Leer lo que pidió el tutor y entregar la versión 2 | Se registra la versión 2 |
| E6 | Decir en qué etapa está y cuántos hitos faltan | Responde correctamente mirando la pantalla |

**Tutor**

| # | Tarea | Se considera lograda cuando… |
| --- | --- | --- |
| T1 | Abrir el enlace de la invitación, crear su cuenta y aceptar | El proyecto aparece como activo |
| T2 | Encontrar qué entregas esperan su revisión | Abre «Mis estudiantes» y localiza la cola |
| T3 | Pedir cambios con un comentario en una entrega | El hito pasa a «Cambios solicitados» |
| T4 | Aprobar una entrega | El hito pasa a «Aprobado» |
| T5 | Identificar qué estudiante tiene un hito atrasado | Señala al estudiante correcto |
| T6 | Cambiar la fecha límite de un hito | La nueva fecha se ve en el hito |
| T7 | Pasar al estudiante a Titulación 2 | La etapa cambia a Titulación 2 |

## Métricas

- **Tasa de éxito sin ayuda** por tarea: tareas logradas sin ayuda dividido entre tareas intentadas.
- **Tiempo por tarea** y **errores** (clics equivocados, mensajes de error, dudas en voz alta).
- **Puntaje SUS** al terminar (abajo).
- **Observaciones:** qué los confundió y qué dijeron que cambiarían.

## Cuestionario SUS

Cada afirmación se responde de 1 («Totalmente en desacuerdo») a 5 («Totalmente de acuerdo»).

1. Creo que me gustaría usar este sistema con frecuencia.
2. Encontré el sistema innecesariamente complejo.
3. Pensé que el sistema era fácil de usar.
4. Creo que necesitaría el apoyo de una persona técnica para poder usar este sistema.
5. Encontré que las diversas funciones del sistema estaban bien integradas.
6. Pensé que había demasiada inconsistencia en este sistema.
7. Imagino que la mayoría de las personas aprenderían a usar este sistema muy rápidamente.
8. Encontré el sistema muy incómodo de usar.
9. Me sentí muy seguro/a usando el sistema.
10. Necesité aprender muchas cosas antes de poder empezar a usar el sistema.

**Cómo se calcula.** En las preguntas impares (1, 3, 5, 7, 9) se resta 1 a la respuesta. En las pares (2, 4, 6, 8, 10)
se resta la respuesta a 5. Se suman las diez cifras y se multiplican por 2,5: el resultado va de 0 a 100. El promedio
de todos los participantes es el puntaje SUS del sistema.

Ejemplo: respuestas 4, 2, 5, 1, 4, 2, 5, 1, 4, 2 → impares: 3+4+3+4+3 = 17; pares: 3+4+3+4+3 = 17; suma 34 × 2,5 = **85**.

## Para el informe

Presenta una tabla con el éxito y el tiempo por tarea, el puntaje SUS de cada participante y el promedio, y una lista de
los problemas encontrados con lo que se cambió. Si citas SUS, verifica antes la referencia original (Brooke, 1996) y
cualquier valor de comparación que menciones, porque no los verifiqué aquí.
