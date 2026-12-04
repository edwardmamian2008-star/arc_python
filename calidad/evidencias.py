# ============================================================================
# calidad/evidencias.py  ->  SUBIR Y VER EVIDENCIAS DOCUMENTALES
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
    # Solo programas del centro del usuario
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario["id_centro"])
    if not id_auto:
        return

    id_evid = selectores.elegir_evidencia("¿A qué evidencia le vas a subir el documento?")
    if id_evid is None:
        return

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
        # Si la autoevaluación estaba solo "programada", ahora ya está en curso
        autoevaluaciones.activar_autoevaluacion(id_auto)
        # Un solo commit para las operaciones: todas se guardan juntas
        database.commit()
        print("✅ Documento subido correctamente.")
    except Exception as err:
        database.rollback()   # deshacer lo que se alcanzó a escribir
        print("❌ Error al subir:", err)


def ver_evidencias_documentales(usuario):
    # Muestra los últimos 30 documentos subidos en programas del centro del usuario
    # (más recientes primero).
    # Une evidencia_documental con evidencia y autoevaluacion para mostrar nombres, no solo ids.
    cursor.execute(
        """SELECT ed.id_evidencia_documental, ed.nombre_documental, ed.tipo_archivo,
                  ed.fecha_documental, e.nombre_evidencia, a.nombre_autoevaluacion
           FROM evidencia_documental ed
           INNER JOIN evidencia e ON ed.id_evidenciaFK = e.id_evidencia
           INNER JOIN autoevaluacion a ON ed.id_autoevaluacionFK = a.id_autoevaluacion
           INNER JOIN registro_calificado rc ON a.id_registro_calificadoFK = rc.id_registro_calificado
           INNER JOIN programa p ON rc.id_programaFK = p.id_programa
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
    for d in docs:
        # d[0]=id  d[1]=nombre archivo  d[2]=tipo  d[3]=fecha  d[4]=evidencia  d[5]=autoevaluación
        print(f"  [{d[0]}] {d[1]} ({d[2]}) - {d[3]}")
        print(f"       Evidencia: {d[4]}")
        print(f"       Autoevaluación: {d[5]}")
        print("  -------------------------")
    ui.pausa()