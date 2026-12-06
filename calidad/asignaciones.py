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


def _mostrar_roles(id_auto, id_evid):
    # Muestra qué roles califican esta evidencia y cuáles ya tienen a alguien asignado,
    # con una barra "Roles asignados: 3/4". Un rol cuenta como asignado cuando al menos
    # UNA persona de ese rol la tiene (roles como Instructor o Aprendiz pueden tener varias).
    roles = autoevaluaciones.roles_de_evidencia(id_auto, id_evid)
    if not roles:
        return
    print("\nRoles que califican esta evidencia:")
    cubiertos = 0
    for nombre, personas in roles:
        if personas > 0:
            cubiertos += 1
            print(f"  ✅ {nombre}  ({personas} asignado{'s' if personas != 1 else ''})")
        else:
            print(f"  ⬜ {nombre}  (sin asignar)")
    ui.mostrar_progreso("Roles asignados", cubiertos, len(roles))


def asignar_evidencia_a_usuario(usuario_actual):
    # Calidad le asigna una evidencia a un usuario para que la evalúe.
    # "usuario_actual" es quien está asignando (se guarda para saber quién fue).
    # Solo programas del centro de quien asigna, y solo autoevaluaciones ABIERTAS (en_curso):
    # si está "programada" o "cerrada", el selector avisa y no deja continuar.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(
        usuario_actual["id_centro"], requiere_en_curso=True
    )
    if not id_auto:
        return

    id_evid = selectores.elegir_evidencia("¿Qué evidencia vas a asignar?", id_auto)
    if id_evid is None:
        return

    # Antes de elegir a quién, se ve cuántos roles ya están asignados (ej. 3/4)
    _mostrar_roles(id_auto, id_evid)

    # --- 6. Usuario a asignar ---
    # Solo se listan usuarios que:
    #   1) tengan uno de los 3 roles que califican ESA evidencia (tabla evidencia_rol)
    #   2) sean del MISMO centro de quien asigna
    #   3) no tengan ya asignada esa evidencia en esta autoevaluación
    # (el orden es el del Excel: primero el rol 1, luego el 2 y el 3)
    print("\nCargando usuarios...")
    cursor.execute(
        """SELECT u.id_usuario, u.nombres_usuario, r.nombre_rol
           FROM usuario u
           INNER JOIN rol r ON u.id_rolFK = r.id_rol
           INNER JOIN evidencia_rol er ON er.id_rolFK = u.id_rolFK
           WHERE er.id_evidenciaFK = %s
             AND u.id_centro_formacionFK = %s
             AND NOT EXISTS (SELECT 1 FROM asignacion_evidencia a
                             WHERE a.id_autoevaluacionFK = %s
                               AND a.id_evidenciaFK = %s
                               AND a.id_usuarioFK = u.id_usuario)
           ORDER BY er.orden_rol, u.nombres_usuario""",
        (id_evid, usuario_actual["id_centro"], id_auto, id_evid)
    )
    usuarios = cursor.fetchall()

    if not usuarios:
        # Se explica qué roles se necesitan, para saber a quién falta registrar
        cursor.execute(
            """SELECT r.nombre_rol FROM evidencia_rol er
               INNER JOIN rol r ON er.id_rolFK = r.id_rol
               WHERE er.id_evidenciaFK = %s ORDER BY er.orden_rol""",
            (id_evid,)
        )
        roles = [x[0] for x in cursor.fetchall()]
        print("No hay usuarios disponibles en tu centro para esta evidencia.")
        if roles:
            print("La califican estos roles: " + ", ".join(roles))
        return

    opciones_user = [(u[0], f"{u[1]} - Rol: {u[2]}") for u in usuarios]
    id_user = ui.elegir_opcion("¿A qué usuario se la vas a asignar?", opciones_user)
    if id_user is None:
        return

    # --- 7. Guardar en BD ---
    # Estado inicial de la asignación:
    #   'cargada'   -> si esa evidencia YA tiene documento en esta autoevaluación
    #                  (se subió antes de asignar): el evaluador puede calificarla ya.
    #   'pendiente' -> si todavía no hay documento: pasará a 'cargada' cuando se suba
    #                  (lo hace subir_evidencias en evidencias.py).
    # Sin esto, subir primero y asignar después dejaba la evidencia 'pendiente'
    # para siempre y el evaluador no podía calificarla.
    cursor.execute(
        """SELECT EXISTS (SELECT 1 FROM evidencia_documental
                          WHERE id_evidenciaFK = %s AND id_autoevaluacionFK = %s)""",
        (id_evid, id_auto)
    )
    hay_documento = cursor.fetchone()[0] == 1
    estado_inicial = "cargada" if hay_documento else "pendiente"

    #   id_usuarioFK        = quien evaluará
    #   id_usuario_asignaFK = quien asigna (el usuario de Calidad que tiene la sesión abierta)
    sql = """INSERT INTO asignacion_evidencia
             (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK, id_usuario_asignaFK, estado)
             VALUES (%s, %s, %s, %s, %s)"""
    try:
        ui.barra_carga("Asignando evidencia")
        cursor.execute(sql, (id_auto, id_evid, id_user, usuario_actual["id"], estado_inicial))
        database.commit()
        print("✅ Evidencia asignada correctamente al usuario.")
        # Barra ya actualizada (después del commit)
        _mostrar_roles(id_auto, id_evid)
        if hay_documento:
            print("   Ya tiene documento: el evaluador puede calificarla de una vez.")
        else:
            print("   Aún no tiene documento: el evaluador podrá calificarla cuando se suba.")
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