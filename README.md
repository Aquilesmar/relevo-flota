# Relevo. Mesa de taller para flotas

En un turno simulado de taller hay cinco casos señalados y tres cupos de revisión. Quise saber si podía usar los datos para decidir por cuáles empezar y dejar claro qué quedaba pendiente para el siguiente turno.

La demo está en docs/index.html. Si estás leyendo el proyecto en GitHub, descargá el archivo y abrilo en tu navegador. Elegí el caso RF-043, escribí por qué lo revisarías, seleccioná una guía y generá el parte. La demo funciona sin Python y reinicia las asignaciones al recargar. En docs/relevo-demo.png dejé una captura del taller con el parte generado.

## ¿Cuántas fallas encuentro con los cupos disponibles?

Usé datos públicos de camiones Scania. Cada registro corresponde a un camión con una falla registrada y la etiqueta indica si el problema está en el sistema de aire a presión (APS). Entrené un modelo de árboles llamado gradient boosting para ver si su puntaje ponía esos casos al principio de la lista.

En la prueba de 16.000 registros, entre los primeros 800 casos encontré 361 de las 375 fallas APS (96,3 %). Esas 800 revisiones también incluyeron 439 casos con fallas de otro tipo. Quedaron 14 fallas APS fuera de los cupos.

Volví al experimento para saber cuánto aportaba el modelo. Entrené una regresión logística y le di los mismos 800 cupos. Encontró 348 fallas APS. Con los mismos cupos, el modelo de árboles encontró 13 fallas más. En notebooks/01_comparacion_por_cupos.ipynb muestro qué cambia al dar más o menos cupos y qué observé al revisar algunos errores.

En la primera prueba también usé otra forma de decidir cuántos casos señalar. Elegí en validación el puntaje de corte con el menor costo según el desafío. Allí, omitir una falla APS cuesta 50 veces más que revisar un caso con otro tipo de falla. Al aplicar el corte en la prueba, quedaron 663 revisiones, 355 fallas APS detectadas y un costo de 13.080 unidades del desafío. Los resultados están en data/evaluation.json.

## ¿Qué pasa al usar el orden de prioridad en un turno?

Tomé 160 registros de la prueba y les puse identificadores ficticios. El puntaje ordena los casos señalados. El supervisor asigna cada cupo y registra su motivo y la guía que usó. El parte recoge esas decisiones y los casos pendientes para que el siguiente turno pueda retomar el trabajo.

También probé qué podía aportar un asistente. Con Claude conectado, la aplicación permite consultar la cola, una ficha o una guía. Los cupos y las asignaciones salen del registro del turno. En las consultas de fichas o guías, la aplicación muestra qué consultó Claude junto a su síntesis. Probé el recorrido con respuestas simuladas. Me queda por medir la exactitud de las respuestas abiertas.

Para llevar la idea a una flota real, tendría que evaluarla con registros propios, separar los datos por vehículo y período y probar el flujo con supervisores.

## Ejecutar el proyecto

Usá Python 3.12 y trabajá desde la carpeta del proyecto.

1. Creá el entorno con python -m venv .venv
2. En PowerShell, activalo con .\.venv\Scripts\Activate.ps1. En Linux o macOS, usá source .venv/bin/activate
3. Instalá las dependencias con python -m pip install -r requirements.txt
4. Iniciá la aplicación con python app.py
5. Abrí 127.0.0.1:5050 en el navegador.

La cola, las guías y el parte funcionan con los datos incluidos. Para hacerle preguntas a Claude, definí ANTHROPIC_API_KEY y ANTHROPIC_MODEL en la terminal antes de iniciar la aplicación. Usá un identificador de modelo habilitado en tu cuenta. Las consultas consumen la API de Anthropic.

## Reproducir el experimento

1. Instalá las dependencias con python -m pip install -r requirements-ml.txt
2. Entrená el modelo y regenerá los resultados con python -m ml.train
3. Corré las pruebas con python -m unittest discover -s tests -v
4. Regenerá la demo con python preview.py

El entrenamiento guarda el ZIP en .cache/aps.zip y verifica su huella. Si ya lo descargaste, podés indicar la ruta con --archive RUTA. Para ejecutar el notebook, instalá también Matplotlib 3.9.2 y JupyterLab 4.2.5. Abrí JupyterLab desde la carpeta del proyecto y ejecutá las celdas en orden.

## Archivos del proyecto

- ml/train.py contiene la lectura de datos, el entrenamiento y la evaluación.
- workshop.py maneja la cola, la asignación de cupos y el parte.
- assistant_api.py hace las consultas a Claude y registra la información que recuperó.
- preview.py genera la demo portátil en docs/index.html.
- tests/ reúne las pruebas del modelo, del turno y del asistente.

## Datos

Scania CV AB. APS Failure at Scania Trucks. UCI Machine Learning Repository. DOI 10.24432/C51S51.
