# ============================================================================
# calidad/autoevaluaciones.py  ->  CREAR / COMPLETAR / ACTIVAR AUTOEVALUACIONES
# Las funciones que escriben NO hacen commit (lo hace quien las llama), salvo
# asegurar_autoevaluaciones, que se usa sola.
# ============================================================================
import config.conexion as conexion
import calidad.fechas as fechas

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def programar_autoevaluaciones(id_registro, inicio, numeros=fechas.NUMEROS_AUTOEVALUACION):
    # Inserta las autoevaluaciones indicadas como "programada" (todavía sin fecha real).
    # Guarda también la fecha programada ORIGINAL (para saber si luego se ajusta).
    # NO hace commit: lo hace quien la llama, para guardar todo junto.
    for n in numeros:
        fecha = fechas.fecha_de_autoevaluacion(inicio, n)
        cursor.execute(
            """INSERT INTO autoevaluacion
               (nombre_autoevaluacion, numero_autoevaluacion, id_registro_calificadoFK,
                fecha_programada, fecha_programada_original, estado_autoevaluacion)
               VALUES (%s, %s, %s, %s, %s, 'programada')""",
            (f"Autoevaluación {n}", n, id_registro, fecha, fecha)
        )


def asegurar_autoevaluaciones(id_registro):
    # Para registros anteriores a este cambio: crea las autoevaluaciones 1 y 2
    # que falten. Si ya están las dos, no hace nada.
    cursor.execute(
        "SELECT fecha_inicio FROM registro_calificado WHERE id_registro_calificado = %s",
        (id_registro,)
    )
    fila = cursor.fetchone()
    if not fila:
        return
    inicio = fechas.a_fecha(fila[0])

    cursor.execute(
        "SELECT numero_autoevaluacion FROM autoevaluacion WHERE id_registro_calificadoFK = %s",
        (id_registro,)
    )
    existentes = {r[0] for r in cursor.fetchall()}
    faltan = [n for n in fechas.NUMEROS_AUTOEVALUACION if n not in existentes]
    if not faltan:
        return

    try:
        programar_autoevaluaciones(id_registro, inicio, faltan)
        database.commit()
        print(f"Se programaron las autoevaluaciones que faltaban: {faltan}")
    except Exception as e:
        database.rollback()
        print("Error al programar autoevaluaciones:", e)


def activar_autoevaluacion(id_auto):
    # Cuando se sube una evidencia o se asigna una, la autoevaluación empieza:
    # pasa de "programada" a "en_curso" y se anota la fecha real de inicio.
    # NO hace commit (lo hace quien la llama).
    cursor.execute(
        """UPDATE autoevaluacion
           SET estado_autoevaluacion = 'en_curso',
               fecha_autoevaluacion = COALESCE(fecha_autoevaluacion, CURDATE())
           WHERE id_autoevaluacion = %s AND estado_autoevaluacion = 'programada'""",
        (id_auto,)
    )