# ============================================================================
# calidad/asignaciones.py  ->  ASIGNAR EVIDENCIAS A EVALUADORES Y GESTIONARLAS
# ============================================================================
import config.conexion as conexion
from utils import ui
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def asignar_evidencia_a_usuario(usuario_actual):
    # Calidad le asigna una evidencia a un usuario para que la evalúe.
    # "usuario_actual" es quien está asignando (se guarda para saber quién fue).
    # Solo programas del centro de quien asigna
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(usuario_actual["id_centro"])
    if not id_auto:
        return

    id_evid = selectores.elegir_evidencia("¿Qué evidencia vas a asignar?")
    if id_evid is None:
        return

    # --- 6. Usuario a asignar ---
    # Se listan TODOS los usuarios con su rol (sin filtrar por centro ni por si
    # el rol es adecuado para esa evidencia).
    print("\nCargando usuarios...")
    cursor.execute("""SELECT u.id_usuario, u.nombres_usuario, r.nombre_rol 
                      FROM usuario u 
                      INNER JOIN rol r ON u.id_rolFK = r.id_rol""") 
    usuarios = cursor.fetchall()
    
    if not usuarios:
        print("No hay usuarios registrados.")
        return
        
    opciones_user = [(u[0], f"{u[1]} - Rol: {u[2]}") for u in usuarios]
    id_user = ui.elegir_opcion("¿A qué usuario se la vas a asignar?", opciones_user)
    if id_user is None:
        return

    # --- 7. Guardar en BD ---
    # Se crea la asignación en estado 'pendiente'.
    #   id_usuarioFK        = quien evaluará
    #   id_usuario_asignaFK = quien asigna (el usuario de Calidad que tiene la sesión abierta)
    sql = """INSERT INTO asignacion_evidencia
             (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK, id_usuario_asignaFK, estado)
             VALUES (%s, %s, %s, %s, 'pendiente')"""
    try:
        ui.barra_carga("Asignando evidencia")
        cursor.execute(sql, (id_auto, id_evid, id_user, usuario_actual["id"]))
        # Si la autoevaluación estaba solo "programada", ahora ya está en curso
        autoevaluaciones.activar_autoevaluacion(id_auto)
        database.commit()
        print("✅ Evidencia asignada correctamente al usuario.")
    except Exception as e:
        database.rollback()
        print("❌ Error al asignar:", e)


def gestionar_asignaciones(usuario):
    # Panel para que Calidad vea las asignaciones de SU centro, lo que opinaron los
    # evaluadores, y pueda borrar una asignación hecha por error.
    print("\n===== GESTIONAR ASIGNACIONES =====")
    
    # 1. Mostrar todas las asignaciones con su estado y observaciones
    # (las más recientes primero, por id descendente)
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, 
               u.nombres_usuario, a.estado, a.observacion_evaluador
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN usuario u ON a.id_usuarioFK = u.id_usuario
        INNER JOIN autoevaluacion au ON a.id_autoevaluacionFK = au.id_autoevaluacion
        INNER JOIN registro_calificado rc ON au.id_registro_calificadoFK = rc.id_registro_calificado
        INNER JOIN programa p ON rc.id_programaFK = p.id_programa
        WHERE p.id_centro_formacionFK = %s
        ORDER BY a.id_asignacion DESC
    """, (usuario["id_centro"],))
    asignaciones = cursor.fetchall()

    if not asignaciones:
        print("No hay asignaciones registradas en el sistema.")
        return

    print("\n--- HISTORIAL DE ASIGNACIONES ---")
    for a in asignaciones:
        # a[0]=id, a[1]=codigo, a[2]=evidencia, a[3]=usuario, a[4]=estado, a[5]=observacion
        print(f"ID Asignación: {a[0]} | Evidencia: [{a[1]}] {a[2]}")
        print(f"  Asignada a: {a[3]}")
        print(f"  Estado: {a[4].upper()}")
        if a[5]:
            print(f"  💬 Observación del Evaluador: {a[5]}")
        print("  --------------------------------------------------")

    # 2. Preguntar si quiere eliminar alguna
    print("\nSi deseas eliminar una asignación (por error), escribe su ID.")
    print("Si no deseas eliminar nada, presiona Enter.")
    id_borrar = input("ID a eliminar (o Enter para salir): ").strip()

    # isdigit() es False si quedó vacío o tiene letras -> entonces no borra nada
    # Solo se puede borrar una asignación de la lista mostrada (las de su centro)
    if id_borrar.isdigit() and int(id_borrar) not in {a[0] for a in asignaciones}:
        print("Ese ID no está en la lista de tu centro.")
    elif id_borrar.isdigit():
        try:
            # Borramos la asignación
            # (se borra directo, sin pedir confirmación; si ya estaba calificada, se pierde la calificación)
            cursor.execute("DELETE FROM asignacion_evidencia WHERE id_asignacion = %s", (id_borrar,))
            database.commit()
            print(f"✅ Asignación #{id_borrar} eliminada correctamente.")
        except Exception as e:
            database.rollback()
            print(f"❌ Error al eliminar: {e}")
    else:
        print("Volviendo al menú...")