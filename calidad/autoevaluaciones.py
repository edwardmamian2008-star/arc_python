# ============================================================================
# calidad/autoevaluaciones.py  ->  CREAR / CERRAR AUTOEVALUACIONES Y SU AVANCE
# Las autoevaluaciones YA NO se crean solas con el registro: la persona de Calidad
# las crea cuando corresponda (Autoevaluaciones -> Crear autoevaluación).
# Las funciones que escriben NO hacen commit (lo hace quien las llama).
# ============================================================================
import config.conexion as conexion
import calidad.fechas as fechas

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


# Largo máximo del nombre (la columna nombre_autoevaluacion es VARCHAR(100))
LARGO_MAX_NOMBRE = 100


def nombre_por_defecto(numero):
    # Nombre que se guarda cuando la persona no escribe uno
    return f"Autoevaluación {numero}"


def etiqueta(numero, nombre):
    # Cómo se MUESTRA una autoevaluación en toda la aplicación:
    #   con nombre   -> "Autoevaluación 1: Diagnóstico inicial"
    #   sin nombre   -> "Autoevaluación 1"
    # En la base solo se guarda lo que escribe la persona; el "Autoevaluación N"
    # se arma aquí con numero_autoevaluacion. Los nombres viejos que dicen
    # exactamente "Autoevaluación N" se muestran igual, sin repetir el texto.
    nombre = (nombre or "").strip()
    if numero is None:
        return nombre or "Autoevaluación"
    base = nombre_por_defecto(numero)
    if not nombre or nombre.lower() == base.lower():
        return base
    return f"{base}: {nombre}"


def pedir_nombre(mensaje, por_defecto):
    # Pide el nombre de una autoevaluación. Si solo presiona Enter, devuelve
    # por_defecto (o sea "Autoevaluación N", que se mostrará sin nombre).
    while True:
        texto = input(f"{mensaje}: ").strip()
        if not texto:
            return por_defecto
        if len(texto) > LARGO_MAX_NOMBRE:
            print(f"  Máximo {LARGO_MAX_NOMBRE} caracteres (escribiste {len(texto)}).")
        else:
            return texto


def avance_autoevaluacion(id_auto):
    # Cuenta cuántas de las evidencias están COMPLETAS en esta autoevaluación.
    # Una evidencia está completa cuando:
    #   1) tiene al menos un documento subido en esta autoevaluación, y
    #   2) tiene asignación y TODAS sus asignaciones ya están calificadas ('revisada').
    # Devuelve (total, completas, sin_documento, sin_calificar).
    # "sin_calificar" incluye también las evidencias que ni siquiera se han asignado.
    cursor.execute(
        """SELECT COUNT(*), SUM(t.doc AND t.cal), SUM(NOT t.doc), SUM(NOT t.cal)
           FROM (
             SELECT e.id_evidencia,
               EXISTS (SELECT 1 FROM evidencia_documental d
                       WHERE d.id_evidenciaFK = e.id_evidencia
                         AND d.id_autoevaluacionFK = %s) AS doc,
               (EXISTS (SELECT 1 FROM asignacion_evidencia s
                        WHERE s.id_evidenciaFK = e.id_evidencia
                          AND s.id_autoevaluacionFK = %s AND s.estado = 'revisada')
                AND NOT EXISTS (SELECT 1 FROM asignacion_evidencia s
                                WHERE s.id_evidenciaFK = e.id_evidencia
                                  AND s.id_autoevaluacionFK = %s AND s.estado <> 'revisada')
               ) AS cal
             FROM evidencia e
           ) t""",
        (id_auto, id_auto, id_auto)
    )
    f = cursor.fetchone()
    return int(f[0] or 0), int(f[1] or 0), int(f[2] or 0), int(f[3] or 0)


def avance_documentos(id_auto):
    # Cuántas evidencias YA tienen al menos un documento subido en esta autoevaluación.
    # Devuelve (total_evidencias, evidencias_con_documento).
    # Sirve para la barra "Evidencias con documento: 12/41" al subir evidencias.
    cursor.execute(
        """SELECT COUNT(*),
                  COALESCE(SUM(EXISTS (SELECT 1 FROM evidencia_documental d
                                       WHERE d.id_evidenciaFK = e.id_evidencia
                                         AND d.id_autoevaluacionFK = %s)), 0)
           FROM evidencia e""",
        (id_auto,)
    )
    f = cursor.fetchone()
    return int(f[0] or 0), int(f[1] or 0)


def avance_condiciones(id_auto):
    # Avance de DOCUMENTOS por condición en una autoevaluación (para los chulitos).
    # Devuelve una fila por condición: (id_condicion, numero, nombre, total_evidencias,
    # evidencias_con_documento). Una condición está COMPLETA cuando todas sus
    # evidencias tienen al menos un documento subido.
    cursor.execute(
        """SELECT c.id_condicion, c.numero_condicion, c.nombre_condicion,
                  COUNT(e.id_evidencia),
                  COALESCE(SUM(EXISTS (SELECT 1 FROM evidencia_documental d
                                       WHERE d.id_evidenciaFK = e.id_evidencia
                                         AND d.id_autoevaluacionFK = %s)), 0)
           FROM condicion c
           LEFT JOIN evidencia e ON e.id_condicionFK = c.id_condicion
           GROUP BY c.id_condicion, c.numero_condicion, c.nombre_condicion
           ORDER BY c.numero_condicion""",
        (id_auto,)
    )
    return [(f[0], f[1], f[2], int(f[3] or 0), int(f[4] or 0)) for f in cursor.fetchall()]


def avance_condicion_de_evidencia(id_auto, id_evid):
    # Avance de documentos de LA CONDICIÓN a la que pertenece una evidencia.
    # Devuelve (numero_condicion, nombre_condicion, total_evidencias, con_documento).
    # Sirve para avisar "condición completa" justo cuando se sube el último documento.
    cursor.execute(
        """SELECT c.numero_condicion, c.nombre_condicion,
                  COUNT(e2.id_evidencia),
                  COALESCE(SUM(EXISTS (SELECT 1 FROM evidencia_documental d
                                       WHERE d.id_evidenciaFK = e2.id_evidencia
                                         AND d.id_autoevaluacionFK = %s)), 0)
           FROM evidencia e
           INNER JOIN condicion c ON c.id_condicion = e.id_condicionFK
           INNER JOIN evidencia e2 ON e2.id_condicionFK = c.id_condicion
           WHERE e.id_evidencia = %s
           GROUP BY c.numero_condicion, c.nombre_condicion""",
        (id_auto, id_evid)
    )
    f = cursor.fetchone()
    return f[0], f[1], int(f[2] or 0), int(f[3] or 0)


def roles_de_evidencia(id_auto, id_evid):
    # Los roles que califican una evidencia (los de la tabla evidencia_rol, en el
    # orden del Excel) y CUÁNTAS personas de cada rol ya tienen asignada esa
    # evidencia en esta autoevaluación.
    # Devuelve una lista de tuplas (nombre_rol, personas_asignadas).
    # Sirve para la barra "Roles asignados: 3/4".
    cursor.execute(
        """SELECT r.nombre_rol,
                  (SELECT COUNT(*)
                   FROM asignacion_evidencia a
                   INNER JOIN usuario u ON u.id_usuario = a.id_usuarioFK
                   WHERE a.id_autoevaluacionFK = %s
                     AND a.id_evidenciaFK = er.id_evidenciaFK
                     AND u.id_rolFK = er.id_rolFK) AS asignados
           FROM evidencia_rol er
           INNER JOIN rol r ON r.id_rol = er.id_rolFK
           WHERE er.id_evidenciaFK = %s
           ORDER BY er.orden_rol""",
        (id_auto, id_evid)
    )
    return cursor.fetchall()


def proximo_numero(id_registro):
    # Decide QUÉ autoevaluación toca crear en un registro. El número lo elige el
    # sistema (no la persona), así nadie se salta la 1, repite una ni inventa una 3:
    #   - si el registro no tiene ninguna            -> toca la 1
    #   - la 2 solo se puede crear si la 1 está cerrada
    #   - máximo 2 por registro (fechas.NUMEROS_AUTOEVALUACION)
    # Devuelve (numero, None) si se puede crear, o (None, "motivo") si no se puede.
    cursor.execute(
        """SELECT numero_autoevaluacion, estado_autoevaluacion
           FROM autoevaluacion WHERE id_registro_calificadoFK = %s
           ORDER BY numero_autoevaluacion""",
        (id_registro,)
    )
    existentes = {fila[0]: fila[1] for fila in cursor.fetchall()}
    for n in fechas.NUMEROS_AUTOEVALUACION:
        if n not in existentes:
            # Las anteriores a n ya están cerradas (si no, se habría salido antes)
            return n, None
        if existentes[n] == "en_curso":
            return None, (f"La Autoevaluación {n} sigue en curso. "
                          f"Ciérrala (Autoevaluaciones → Cerrar) antes de crear la siguiente.")
        if existentes[n] != "cerrada":
            return None, (f"La Autoevaluación {n} ya existe con estado '{existentes[n]}' "
                          f"(viene de una versión anterior del programa).")
    return None, "Este registro ya tiene sus 2 autoevaluaciones creadas y cerradas."


def crear_autoevaluacion(id_registro, numero, nombre):
    # CREA la autoevaluación y la deja ABIERTA (en_curso) desde hoy.
    # La fecha programada se calcula sola desde el inicio del registro:
    # la 1 a los 30 meses y la 2 a los 60 (fechas.fecha_de_autoevaluacion).
    # Quien la llama debe haber comprobado antes con proximo_numero().
    # NO hace commit. Devuelve el id de la autoevaluación creada.
    cursor.execute(
        "SELECT fecha_inicio FROM registro_calificado WHERE id_registro_calificado = %s",
        (id_registro,)
    )
    inicio = fechas.a_fecha(cursor.fetchone()[0])
    fecha = fechas.fecha_de_autoevaluacion(inicio, numero)
    cursor.execute(
        """INSERT INTO autoevaluacion
           (nombre_autoevaluacion, numero_autoevaluacion, id_registro_calificadoFK,
            fecha_programada, fecha_programada_original,
            fecha_autoevaluacion, estado_autoevaluacion)
           VALUES (%s, %s, %s, %s, %s, CURDATE(), 'en_curso')""",
        (nombre, numero, id_registro, fecha, fecha)
    )
    return cursor.lastrowid


def cerrar_autoevaluacion(id_auto):
    # CIERRA la autoevaluación (en_curso -> cerrada).
    # Quien la llama debe haber comprobado antes que está completa.
    # NO hace commit.
    cursor.execute(
        """UPDATE autoevaluacion SET estado_autoevaluacion = 'cerrada'
           WHERE id_autoevaluacion = %s AND estado_autoevaluacion = 'en_curso'""",
        (id_auto,)
    )
    