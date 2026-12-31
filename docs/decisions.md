# Decisiones del proyecto

Este archivo resume las decisiones vigentes y los puntos pendientes.
La referencia completa es el documento Bases_del_proyecto_Monte_Carlo_v1_0.docx,
versión 1.0, del 16 de octubre de 2026.

  ## Decisiones aprobadas

    ### Alcance

    - El proyecto tiene fines de investigación, aprendizaje y portfolio.
    - La primera etapa incluye todas las acciones de los paneles Líder y General,
      distinguiendo sus clases.
    - CEDEAR se incorporará después de completar y validar la etapa de acciones.
    - No se ejecutarán operaciones reales ni se ofrecerá asesoramiento personalizado.
    - No se utilizarán suscripciones ni servicios pagos.

    ### Datos y herramientas

    - El desarrollo se realizará en Python y los informes se prepararán en Power BI.
    - La fuente inicial de datos será yfinance.
    - El objetivo será el precio nominal de cierre en pesos argentinos.
    - Los datos serán diarios y se utilizarán después de confirmar el cierre.
    - Cada origen de pronóstico utilizará como máximo los últimos doce meses.
    - Se exigirán al menos 140 ruedas válidas conocidas en ese momento.
    - Los dividendos y desdoblamientos deberán tratarse sin duplicar ajustes.
    - Las empresas sin datos suficientes permanecerán en el catálogo.

    ### Detección de movimientos extremos

    - Se utilizará el rango intercuartílico (IQR) para identificar
      variaciones de precio inusuales en cada instrumento.
    - El multiplicador inicial será de 1,5 y podrá configurarse.
    - Los límites se calcularán a partir del primer y tercer cuartil.
    - Se conservarán todas las cotizaciones originales.
    - Los movimientos extremos se identificarán para su revisión,
      sin eliminarlos ni modificar sus valores automáticamente.
    - El tratamiento de estos movimientos dentro de la simulación
      permanece pendiente de evaluación.

    Para la detección histórica de movimientos extremos se aplicarán
    los siguientes criterios:

    - Se exigirán inicialmente 30 variaciones anteriores utilizables
      para calcular los límites estadísticos.
    - La cantidad mínima de variaciones será configurable.
    - Se utilizarán las variaciones disponibles dentro de los doce
      meses anteriores a la fecha evaluada.
    - La variación evaluada quedará fuera del cálculo de sus
      propios límites.
    - Cuando el historial resulte insuficiente, se registrará que
      la detección de movimientos extremos está pendiente.
    - La falta de historial para calcular el IQR no invalidará
      por sí sola una cotización.

    Este requisito es independiente del mínimo de 140 ruedas
    válidas establecido para realizar pronósticos.

    ### Simulación y evaluación

    - Monte Carlo será el método de simulación.
    - Los horizontes serán de una a diez ruedas futuras.
    - La separación inicial será cronológica: 70 % para entrenamiento y 30 % para prueba.
    - Se necesitarán al menos 200 observaciones para obtener inicialmente
      140 en entrenamiento. Esto no garantiza suficientes ejemplos para cualquier modelo.
    - La selección del procedimiento se realizará dentro del entrenamiento.
    - La información futura no podrá utilizarse para construir ni elegir el pronóstico.
    - La referencia obligatoria será mantener el último cierre observado.
    - Cada pronóstico se evaluará cuando esté disponible su cierre objetivo.

    ### Clasificación de las ruedas bursátiles

    Cada cotización se clasificará según la calidad de sus datos
    y la información disponible sobre la actividad bursátil.

    Se establecen cuatro estados posibles:
    - Válida. Cumple todos los requisitos establecidos.
    - Válida con observaciones. Presenta alguna particularidad
      que debe registrarse, pero permite utilizar la cotización.
    - Pendiente de revisión. La información disponible resulta
      insuficiente para confirmar su validez.
    - Inválida. Incumple alguna condición obligatoria.

    Para determinar si un instrumento alcanza el mínimo de
    140 ruedas válidas, se aplicarán los siguientes criterios:
    - Se contabilizarán las ruedas válidas y las válidas
      con observaciones.
    - Las cotizaciones con volumen cero o desconocido quedarán
      pendientes de revisión y no se contabilizarán hasta que
      se resuelva su situación.
    - Los cierres repetidos con volumen positivo se admitirán
      siempre que cumplan los demás requisitos.
    - Los movimientos extremos se conservarán y se identificarán
      como observaciones cuando cumplan los demás requisitos.
    - Las ruedas sin cotización se registrarán por separado
      como datos faltantes.

    Se conservarán los datos originales y se registrarán los
    motivos de cada clasificación.
    
    Los umbrales numéricos de liquidez se definirán después
    de analizar una muestra más amplia del mercado argentino.

    ### Registro e informes

    - Los pronósticos originales se conservarán; las correcciones quedarán registradas.
    - La generación y la evaluación serán diarias.
    - El informe se actualizará semanalmente y mostrará las fechas correspondientes.
    - Cuando no corresponda emitir un pronóstico, se mostrará
      “Estimación no disponible” junto con el motivo.
    - La primera versión no incluirá comisiones ni rentabilidad neta de impuestos.

    ### Almacenamiento y trazabilidad

    - Se utilizará SQLite como base de datos local principal.
    - La conexión se realizará mediante la biblioteca sqlite3 de Python.
    - Cada usuario podrá generar su propia base de datos mediante
      el código y las instrucciones disponibles en el repositorio.
    - Los archivos de la base de datos quedarán excluidos de Git.
    - Se conservarán las cotizaciones originales, los eventos
      corporativos y los resultados de los controles de calidad.
    - Cada descarga tendrá registrada su procedencia, fecha y hora.
    - Las correcciones conservarán una referencia a los registros
      anteriores y el motivo de la modificación.

    La solución mantendrá el requisito de funcionamiento sin
    suscripciones, servidores externos ni servicios pagos.

    ### Estructura inicial de la base de datos

    La base de datos contará inicialmente con siete tablas.

    - catalog_snapshots: conserva las distintas versiones del catálogo
      de instrumentos y su procedencia.
    - instruments: registra los instrumentos pertenecientes a cada
      versión del catálogo.
    - downloads: conserva la información de cada descarga realizada.
    - daily_quotes: almacena las cotizaciones diarias originales.
    - corporate_actions: registra los dividendos y desdoblamientos.
    - quote_assessments: conserva los resultados de los controles
      de calidad de cada cotización.
    - assessment_reasons: registra los motivos de cada clasificación.

    Cada versión del catálogo conservará la información disponible
    en su fecha de referencia.

    Los cambios posteriores en la composición de los paneles o en
    los símbolos de los instrumentos no modificarán los registros
    históricos.

  ## Objetivo provisional

  Evaluar si al menos el 90 % de los pronósticos publicados y maduros,
  a diez ruedas, tiene un error porcentual absoluto no superior al 5 %.

  Este objetivo no representa una precisión demostrada ni una garantía.
  El porcentaje de error se calcula respecto del precio observado.

  ## Decisiones pendientes

  - P01: elegir los modelos de rendimientos, volatilidad e innovaciones,
    sus parámetros y el tratamiento matemático de los eventos.
  - P02: definir la frecuencia y la política de reentrenamiento.
  - P03: definir la estimación puntual, los intervalos y los eventos
    cuyas probabilidades se informarán.
  - P04: definir la evidencia mínima, cómo medir la incertidumbre
    y las reglas para habilitar o suspender estimaciones.

  También deben concretarse el calendario, los criterios de liquidez,
  la cantidad de simulaciones, las semillas, las tolerancias y los
  detalles de ejecución.

  Quedan pendientes la definición detallada de los campos y
  restricciones de cada tabla y el procedimiento de creación
  y actualización de la base de datos.

  ## Control de cambios

  Las propuestas pendientes no se implementarán como decisiones aprobadas.
  Cada resolución deberá registrarse y reflejarse en una actualización
  de la especificación, conservando la versión anterior.

    ### Versión 1.1

    Se incorpora el rango intercuartílico como herramienta de control
    de calidad de las variaciones de precio. Se conserva la versión 1.0
    como referencia de las decisiones originales.

    ### Versión 1.2

    Se establecen los criterios de clasificación de las ruedas
    bursátiles y su tratamiento para calcular el historial mínimo
    necesario para realizar pronósticos.

    Se distingue entre cotizaciones válidas, válidas con
    observaciones, pendientes de revisión e inválidas.

    Queda pendiente la definición de los umbrales numéricos
    de liquidez.


    ### Versión 1.3

    Se establece un mínimo configurable de 30 variaciones anteriores
    para la detección histórica de movimientos extremos.

    Los límites estadísticos se calcularán utilizando únicamente
    información anterior a la fecha evaluada, evitando que las
    observaciones futuras influyan en los resultados históricos.

    ### Versión 1.4

    Se aprueba SQLite como sistema de almacenamiento local.

    La elección permite conservar el historial de datos, realizar
    consultas mediante SQL y mantener la integración con Python
    sin incorporar costos adicionales.


    ### Versión 1.5

    Se aprueba la estructura inicial de siete tablas para almacenar
    el catálogo de instrumentos, las descargas, las cotizaciones,
    los eventos corporativos y los controles de calidad.

    Se establece la conservación de las distintas versiones del
    catálogo para poder reconstruir la información disponible
    en cada momento.