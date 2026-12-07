# ============================================================================
# calidad/evidencias.py  ->  SUBIR Y VER EVIDENCIAS DOCUMENTALES
# Al ver las evidencias documentales se muestra, para cada una, cuántos de sus roles ya
# la calificaron (ej. 3/4) y cuáles faltan.
# ============================================================================
import datetime
import config.conexion as conexion
from utils import ui
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def subir_evidencias(usuario):
    # Flujo: programa -> registro -> autoevaluación -> condición -> evidencia -> "subir".
    # Solo programas del centro del usuario, y solo autoevaluaciones ABIERTAS (en_curso):
    # si está "programada" o "cerrada", el selector avisa y no deja continuar.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(
        usuario["id_centro"], requiere_en_curso=True
    )
    if not id_auto:
        return

    # Avance actual: cuántas evidencias ya tienen documento en esta autoevaluación
    total, con_doc = autoevaluaciones.avance_documentos(id_auto)
    print("\nAvance de documentos de esta autoevaluación:")
    ui.mostrar_progreso("Evidencias con documento", con_doc, total)

    id_evid = selectores.elegir_evidencia("¿A qué evidencia le vas a subir el documento?", id_auto)
    if id_evid is None:
        return

    # Avance de la condición ANTES de subir (para avisar si este documento la completa)
    cond_antes = autoevaluaciones.avance_condicion_de_evidencia(id_auto, id_evid)

    # --- 6. Subir archivo ---
    # IMPORTANTE: aquí NO se copia ningún archivo real; solo se guarda el
    # NOMBRE y una ruta de texto en la base de datos.
    archivo = ui.pedir_texto("Nombre del archivo (ej: informe.pdf)")
    ruta = "documentos/" + archivo
    # tipo = lo que está después del último punto (pdf, docx...). Sin punto -> "desconocido"
    tipo = archivo.split(".")[-1] if "." in archivo else "desconocido"
    fecha = datetime.date.today()

    try:
        ui.barra_carga("Subiendo documento", duracion=1.0)
        # Insertar documento
        cursor.execute(
            """INSERT INTO evidencia_documental
               (nombre_documental, tipo_archivo, ruta_archivo, fecha_documental,
                id_evidenciaFK, id_autoevaluacionFK)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (archivo, tipo, ruta, fecha, id_evid, id_auto)
        )
        # Actualizar estado de la asignación
        # Si esa evidencia ya estaba asignada a alguien ('pendiente'), pasa a
        # 'cargada' para avisarle al evaluador que ya hay documento para revisar.
        cursor.execute(
            """UPDATE asignacion_evidencia
               SET estado = 'cargada'
               WHERE id_evidenciaFK = %s AND id_autoevaluacionFK = %s AND estado = 'pendiente'""",
            (id_evid, id_auto)
        )
        # Ya NO se abre la autoevaluación sola: se abre desde el menú Autoevaluaciones.
        # Un solo commit para las operaciones: todas se guardan juntas
        database.commit()
        print("✅ Documento subido correctamente.")
        # Avance ya actualizado (después del commit). Si están todas, se avisa.
        total, con_doc = autoevaluaciones.avance_documentos(id_auto)
        ui.mostrar_progreso("Evidencias con documento", con_doc, total)
        # Si con este documento la condición quedó completa, se avisa (solo la primera vez)
        num_c, nom_c, tot_c, doc_c = autoevaluaciones.avance_condicion_de_evidencia(id_auto, id_evid)
        if doc_c >= tot_c and cond_antes[3] < cond_antes[2]:
            print(f"  ✅ Condición ({num_c}) {nom_c}: COMPLETA ({doc_c}/{tot_c} evidencias con documento)")
        if total > 0 and con_doc >= total:
            print("  🎉 Ya están cargadas TODAS las evidencias de esta autoevaluación.")
    except Exception as err:
        database.rollback()   # deshacer lo que se alcanzó a escribir
        print("❌ Error al subir:", err)


def _roles_pendientes(id_auto, id_evid):
    # Los roles de una evidencia que TODAVÍA NO la han calificado completa, en el orden
    # del Excel. Devuelve una lista de (nombre_rol, personas_asignadas, personas_que_calificaron).
    # La regla es la misma de la vista v_nota_evidencia: un rol cuenta como "calificó"
    # cuando tiene personas asignadas y TODAS ya calificaron.
    # Los roles salen de la copia de esta autoevaluación (autoevaluacion_evidencia_rol).
    cursor.execute(
        """SELECT r.nombre_rol, COALESCE(v.asignados, 0), COALESCE(v.evaluadores, 0)
           FROM autoevaluacion_evidencia_rol aer
           INNER JOIN rol r ON r.id_rol = aer.id_rolFK
           LEFT JOIN v_nota_rol_evidencia v
                  ON v.id_autoevaluacionFK = aer.id_autoevaluacionFK
                 AND v.id_evidenciaFK = aer.id_evidenciaFK
                 AND v.id_rolFK = aer.id_rolFK
           WHERE aer.id_autoevaluacionFK = %s AND aer.id_evidenciaFK = %s
             AND NOT (COALESCE(v.asignados, 0) > 0 AND v.evaluadores = v.asignados)
           ORDER BY aer.orden_rol""",
        (id_auto, id_evid)
    )
    return cursor.fetchall()


def ver_evidencias_documentales(usuario):
    # Muestra los últimos 30 documentos subidos en programas del centro del usuario
    # (más recientes primero).
    # Une evidencia_documental con evidencia y autoevaluacion para mostrar nombres, no solo ids.
    # Además trae de la vista v_nota_evidencia cuántos roles ya calificaron la evidencia
    # y cuántos se esperan (LEFT JOIN: si la autoevaluación no tiene copia de roles, no se muestra).
    cursor.execute(
        """SELECT ed.id_evidencia_documental, ed.nombre_documental, ed.tipo_archivo,
                  ed.fecha_documental, e.nombre_evidencia, a.nombre_autoevaluacion,
                  a.numero_autoevaluacion, ed.id_evidenciaFK, ed.id_autoevaluacionFK,
                  ne.roles_que_calificaron, ne.roles_esperados
           FROM evidencia_documental ed
           INNER JOIN evidencia e ON ed.id_evidenciaFK = e.id_evidencia
           INNER JOIN autoevaluacion a ON ed.id_autoevaluacionFK = a.id_autoevaluacion
           INNER JOIN registro_calificado rc ON a.id_registro_calificadoFK = rc.id_registro_calificado
           INNER JOIN programa p ON rc.id_programaFK = p.id_programa
           LEFT JOIN v_nota_evidencia ne
                  ON ne.id_evidenciaFK = ed.id_evidenciaFK
                 AND ne.id_autoevaluacionFK = ed.id_autoevaluacionFK
           WHERE p.id_centro_formacionFK = %s
           ORDER BY ed.fecha_documental DESC
           LIMIT 30""",
        (usuario["id_centro"],)
    )
    docs = cursor.fetchall()
    if not docs:
        print("\nNo hay evidencias documentales cargadas")
        return

    print("\n===== EVIDENCIAS DOCUMENTALES (últimas 30) =====")
    # Si una evidencia tiene varios documentos, sus roles pendientes se consultan una sola vez
    pendientes_por_evidencia = {}
    for d in docs:
        # d[0]=id  d[1]=nombre archivo  d[2]=tipo  d[3]=fecha  d[4]=evidencia  d[5]=nombre autoevaluación  d[6]=número
        # d[7]=id evidencia  d[8]=id autoevaluación  d[9]=roles que calificaron  d[10]=roles esperados
        print(f"  [{d[0]}] {d[1]} ({d[2]}) - {d[3]}")
        print(f"       Evidencia: {d[4]}")
        # Se muestra como "Autoevaluación N: nombre"
        print(f"       {autoevaluaciones.etiqueta(d[6], d[5])}")

        # Roles que ya calificaron esta evidencia (ej. 3/4) y cuáles faltan
        esperados = int(d[10] or 0)
        if esperados > 0:
            calificaron = int(d[9] or 0)
            linea = f"       Roles que ya la calificaron: {ui.barra_progreso(calificaron, esperados, ancho=12)}"
            if calificaron >= esperados:
                linea += "  ✅ COMPLETA"
            print(linea)
            if calificaron < esperados:
                clave = (d[8], d[7])
                if clave not in pendientes_por_evidencia:
                    pendientes_por_evidencia[clave] = _roles_pendientes(d[8], d[7])
                # p[0]=rol  p[1]=personas asignadas  p[2]=personas que ya calificaron
                faltan = [
                    f"{p[0]} (sin asignar)" if p[1] == 0 else f"{p[0]} ({p[2]}/{p[1]} personas)"
                    for p in pendientes_por_evidencia[clave]
                ]
                print(f"       Faltan: {', '.join(faltan)}")
        print("  -------------------------")
    ui.pausa()