# ============================================================================
# calidad/asignaciones.py  ->  ASIGNAR EVIDENCIAS A EVALUADORES Y GESTIONARLAS
# ============================================================================
import config.conexion as conexion
from utils import ui
import calidad.autoevaluaciones as autoevaluaciones
import calidad.selectores as selectores
import calidad.reparto as reparto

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
        # Si Calidad lo había excluido antes, al asignarlo a mano deja de estar excluido
        cursor.execute(
            """DELETE FROM asignacion_excluida
               WHERE id_autoevaluacionFK = %s AND id_evidenciaFK = %s AND id_usuarioFK = %s""",
            (id_auto, id_evid, id_user)
        )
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


# ============================================================================
# GESTIONAR ASIGNACIONES (Paso D: excepciones al reparto automático)
# Regla: cuando Calidad QUITA a alguien de una evidencia, además de borrar la
# asignación se anota en asignacion_excluida. Así el reparto automático (que corre
# al registrarse y al entrar) NO se la vuelve a dar. Si el rol tiene cupo libre, el
# sistema asigna a OTRA persona del rol (la de menos carga).
# ============================================================================
def _si(texto):
    # Pregunta de sí/no; el valor por defecto es "no"
    return input(f"{texto} (si/no) [no]: ").strip().lower() in ("si", "sí", "s")


def _estado_inicial(id_auto, id_evid):
    # 'cargada' si la evidencia ya tiene documento en esta autoevaluación; si no, 'pendiente'
    cursor.execute(
        """SELECT EXISTS (SELECT 1 FROM evidencia_documental
                          WHERE id_evidenciaFK = %s AND id_autoevaluacionFK = %s)""",
        (id_evid, id_auto)
    )
    return "cargada" if cursor.fetchone()[0] == 1 else "pendiente"


def _quitar_asignacion(id_asignacion):
    # Borra la asignación Y la anota como excluida. NO hace commit.
    # Devuelve (ok, motivo, id_autoevaluacion). No deja tocar autoevaluaciones cerradas.
    cursor.execute(
        """SELECT a.id_autoevaluacionFK, a.id_evidenciaFK, a.id_usuarioFK, au.estado_autoevaluacion
           FROM asignacion_evidencia a
           INNER JOIN autoevaluacion au ON au.id_autoevaluacion = a.id_autoevaluacionFK
           WHERE a.id_asignacion = %s""",
        (id_asignacion,)
    )
    fila = cursor.fetchone()
    if not fila:
        return False, "Esa asignación ya no existe.", None
    id_auto, id_evid, id_user, estado_auto = fila
    if estado_auto != "en_curso":
        return False, "La autoevaluación no está abierta; ya no admite cambios.", id_auto
    cursor.execute(
        """INSERT IGNORE INTO asignacion_excluida
           (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK) VALUES (%s, %s, %s)""",
        (id_auto, id_evid, id_user)
    )
    cursor.execute("DELETE FROM asignacion_evidencia WHERE id_asignacion = %s", (id_asignacion,))
    return True, "", id_auto


def _quitar_con_confirmacion(id_asignacion, descripcion, estado, nota):
    # Pide confirmación, quita al evaluador (con exclusión) y completa el cupo si hay otra
    # persona del rol disponible. Hace su propio commit. Devuelve True si se quitó.
    print(f"\nVas a quitar: {descripcion}")
    if estado == "revisada" and nota is not None:
        print(f"⚠️  Ya la calificó ({nota:.2f}); esa calificación se perderá.")
    print("   No se le volverá a asignar esta evidencia (queda como excluido).")
    print("   Si el rol tiene cupo libre, el sistema asignará a otra persona del rol.")
    if not _si("¿Quitarlo?"):
        print("No se quitó nada.")
        return False
    try:
        ok, motivo, id_auto = _quitar_asignacion(id_asignacion)
        if not ok:
            database.rollback()
            print(f"❌ {motivo}")
            return False
        nuevas = reparto.sincronizar_asignaciones(id_auto)
        database.commit()
        print("✅ Evaluador quitado y registrado como excluido.")
        if nuevas:
            print(f"   El sistema completó {nuevas} asignación(es) con otras personas del rol.")
        return True
    except Exception as e:
        database.rollback()
        print(f"❌ Error al quitar: {e}")
        return False


def gestionar_asignaciones(usuario):
    # Panel de Calidad sobre las asignaciones de SU centro.
    while True:
        print("""
===== GESTIONAR ASIGNACIONES =====
  1 - Ver historial de asignaciones (y quitar una por ID)
  2 - Evaluadores de una evidencia (agregar, quitar, restaurar, reabrir nota)
  3 - Volver
""")
        opcion = input("Elige una opción: ").strip()
        if opcion == "1":
            _historial(usuario)
        elif opcion == "2":
            gestionar_evaluadores_evidencia(usuario)
        elif opcion == "3":
            break
        else:
            print("Opción no válida")


def _historial(usuario):
    # 1. Mostrar todas las asignaciones con su estado, nota y observación del evaluador
    # (las más recientes primero, por id descendente)
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia,
               u.nombres_usuario, a.estado, a.observacion_evaluador, a.nota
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
        # a[0]=id, a[1]=codigo, a[2]=evidencia, a[3]=usuario, a[4]=estado, a[5]=observación, a[6]=nota
        print(f"ID Asignación: {a[0]} | Evidencia: [{a[1]}] {a[2]}")
        print(f"  Asignada a: {a[3]}")
        print(f"  Estado: {a[4].upper()}" + (f" | Nota: {a[6]:.2f}" if a[6] is not None else ""))
        if a[5]:
            print(f"  💬 Observación del Evaluador: {a[5]}")
        print("  --------------------------------------------------")

    # 2. Preguntar si quiere quitar alguna
    print("\nSi deseas quitar una asignación (por error), escribe su ID.")
    print("Si no deseas quitar nada, presiona Enter.")
    id_borrar = input("ID a quitar (o Enter para salir): ").strip()

    # isdigit() es False si quedó vacío o tiene letras -> entonces no quita nada
    # Solo se puede quitar una asignación de la lista mostrada (las de su centro)
    elegida = next((a for a in asignaciones if str(a[0]) == id_borrar), None)
    if id_borrar.isdigit() and elegida is None:
        print("Ese ID no está en la lista de tu centro.")
    elif elegida is not None:
        _quitar_con_confirmacion(elegida[0], f"[{elegida[1]}] {elegida[2]} — {elegida[3]}",
                                 elegida[4], elegida[6])
    else:
        print("Volviendo al menú...")


def _asignados_de(id_auto, id_evid):
    # Quién tiene esta evidencia: (id_asignacion, id_usuario, nombre completo, rol, estado, nota)
    cursor.execute(
        """SELECT a.id_asignacion, u.id_usuario,
                  CONCAT(u.nombres_usuario, ' ', COALESCE(u.apellidos_usuario, '')),
                  r.nombre_rol, a.estado, a.nota
           FROM asignacion_evidencia a
           INNER JOIN usuario u ON u.id_usuario = a.id_usuarioFK
           INNER JOIN rol r ON r.id_rol = u.id_rolFK
           WHERE a.id_autoevaluacionFK = %s AND a.id_evidenciaFK = %s
           ORDER BY r.nombre_rol, u.nombres_usuario""",
        (id_auto, id_evid)
    )
    return cursor.fetchall()


def _excluidos_de(id_auto, id_evid):
    # A quién Calidad sacó de esta evidencia: (id_usuario, nombre completo, rol)
    cursor.execute(
        """SELECT u.id_usuario,
                  CONCAT(u.nombres_usuario, ' ', COALESCE(u.apellidos_usuario, '')),
                  r.nombre_rol
           FROM asignacion_excluida x
           INNER JOIN usuario u ON u.id_usuario = x.id_usuarioFK
           INNER JOIN rol r ON r.id_rol = u.id_rolFK
           WHERE x.id_autoevaluacionFK = %s AND x.id_evidenciaFK = %s
           ORDER BY r.nombre_rol, u.nombres_usuario""",
        (id_auto, id_evid)
    )
    return cursor.fetchall()


def _mostrar_evaluadores(id_auto, id_evid):
    _mostrar_roles(id_auto, id_evid)
    print("\nEvaluadores de esta evidencia:")
    asignados = _asignados_de(id_auto, id_evid)
    if not asignados:
        print("  (nadie todavía)")
    for a in asignados:
        # a[2]=nombre a[3]=rol a[4]=estado a[5]=nota
        icono = "🟢" if a[4] == "cargada" else "🔴" if a[4] == "pendiente" else "✅"
        nota = f" → {a[5]:.2f}" if a[5] is not None else ""
        print(f"  {icono} {a[2].strip()}  ({a[3]})  {a[4].upper()}{nota}")
    excluidos = _excluidos_de(id_auto, id_evid)
    if excluidos:
        print("\nExcluidos (el reparto automático no se la asigna):")
        for x in excluidos:
            print(f"  ⛔ {x[1].strip()}  ({x[2]})")


def gestionar_evaluadores_evidencia(usuario):
    # Agregar / quitar / restaurar evaluadores de UNA evidencia y reabrir una calificación.
    # Solo autoevaluaciones abiertas (en_curso) de programas del centro de quien gestiona.
    id_registro, id_auto = selectores.elegir_hasta_autoevaluacion(
        usuario["id_centro"], requiere_en_curso=True
    )
    if not id_auto:
        return
    id_evid = selectores.elegir_evidencia("¿De qué evidencia vas a gestionar los evaluadores?", id_auto)
    if id_evid is None:
        return

    # Por si la autoevaluación es vieja y no tiene su copia de roles (INSERT IGNORE: no duplica)
    try:
        reparto.copiar_roles(id_auto)
        database.commit()
    except Exception as e:
        database.rollback()
        print(f"⚠️  No se pudo preparar los roles de la autoevaluación: {e}")
        return

    while True:
        _mostrar_evaluadores(id_auto, id_evid)
        print("""
  1 - Agregar un evaluador
  2 - Quitar un evaluador
  3 - Restaurar un evaluador excluido
  4 - Reabrir una calificación (el evaluador la califica de nuevo)
  5 - Volver
""")
        opcion = input("Elige una opción: ").strip()
        if opcion == "1":
            _agregar_evaluador(usuario, id_auto, id_evid)
        elif opcion == "2":
            _quitar_evaluador(id_auto, id_evid)
        elif opcion == "3":
            _restaurar_excluido(id_auto, id_evid)
        elif opcion == "4":
            _reabrir_calificacion(id_auto, id_evid)
        elif opcion == "5":
            break
        else:
            print("Opción no válida")


def _agregar_evaluador(usuario, id_auto, id_evid):
    # Personas del centro con un rol que califica esta evidencia y que aún no la tienen.
    # Si alguien estaba excluido, aparece marcado y al agregarlo deja de estar excluido.
    cursor.execute(
        """SELECT u.id_usuario, u.nombres_usuario, u.apellidos_usuario, r.nombre_rol,
                  EXISTS (SELECT 1 FROM asignacion_excluida x
                          WHERE x.id_autoevaluacionFK = %s AND x.id_evidenciaFK = %s
                            AND x.id_usuarioFK = u.id_usuario)
           FROM usuario u
           INNER JOIN rol r ON r.id_rol = u.id_rolFK
           INNER JOIN autoevaluacion_evidencia_rol er
                   ON er.id_rolFK = u.id_rolFK
                  AND er.id_autoevaluacionFK = %s AND er.id_evidenciaFK = %s
           WHERE u.id_centro_formacionFK = %s
             AND NOT EXISTS (SELECT 1 FROM asignacion_evidencia a
                             WHERE a.id_autoevaluacionFK = %s AND a.id_evidenciaFK = %s
                               AND a.id_usuarioFK = u.id_usuario)
           ORDER BY er.orden_rol, u.nombres_usuario""",
        (id_auto, id_evid, id_auto, id_evid, usuario["id_centro"], id_auto, id_evid)
    )
    candidatos = cursor.fetchall()
    if not candidatos:
        print("\nNo hay más personas del centro con un rol que califique esta evidencia.")
        return
    opciones = [
        (c[0], f"{c[1]} {c[2] or ''} - Rol: {c[3]}" + ("  ⛔ (estaba excluido)" if c[4] else ""))
        for c in candidatos
    ]
    id_user = ui.elegir_opcion("¿A quién vas a agregar?", opciones)
    if id_user is None:
        return
    try:
        cursor.execute(
            """INSERT INTO asignacion_evidencia
               (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK, id_usuario_asignaFK, estado)
               VALUES (%s, %s, %s, %s, %s)""",
            (id_auto, id_evid, id_user, usuario["id"], _estado_inicial(id_auto, id_evid))
        )
        cursor.execute(
            """DELETE FROM asignacion_excluida
               WHERE id_autoevaluacionFK = %s AND id_evidenciaFK = %s AND id_usuarioFK = %s""",
            (id_auto, id_evid, id_user)
        )
        database.commit()
        print("✅ Evaluador agregado.")
    except Exception as e:
        database.rollback()
        print(f"❌ Error al agregar: {e}")


def _quitar_evaluador(id_auto, id_evid):
    asignados = _asignados_de(id_auto, id_evid)
    if not asignados:
        print("\nNadie tiene asignada esta evidencia.")
        return
    opciones = [(a[0], f"{a[2].strip()} ({a[3]}) - {a[4]}") for a in asignados]
    id_asignacion = ui.elegir_opcion("¿A quién vas a quitar?", opciones)
    if id_asignacion is None:
        return
    a = next(x for x in asignados if x[0] == id_asignacion)
    _quitar_con_confirmacion(id_asignacion, f"{a[2].strip()} ({a[3]})", a[4], a[5])


def _restaurar_excluido(id_auto, id_evid):
    excluidos = _excluidos_de(id_auto, id_evid)
    if not excluidos:
        print("\nNo hay evaluadores excluidos en esta evidencia.")
        return
    opciones = [(x[0], f"{x[1].strip()} ({x[2]})") for x in excluidos]
    id_user = ui.elegir_opcion("¿A quién vas a restaurar? (volverá a poder asignarse)", opciones)
    if id_user is None:
        return
    try:
        cursor.execute(
            """DELETE FROM asignacion_excluida
               WHERE id_autoevaluacionFK = %s AND id_evidenciaFK = %s AND id_usuarioFK = %s""",
            (id_auto, id_evid, id_user)
        )
        # Si al rol le falta cupo, el reparto puede asignársela de nuevo (o a otra persona)
        nuevas = reparto.sincronizar_asignaciones(id_auto)
        database.commit()
        print("✅ Restaurado: el reparto automático ya puede volver a asignarle esta evidencia.")
        if nuevas:
            print(f"   El sistema completó {nuevas} asignación(es) que faltaban.")
    except Exception as e:
        database.rollback()
        print(f"❌ Error al restaurar: {e}")


def _reabrir_calificacion(id_auto, id_evid):
    # Deja la calificación de un evaluador sin nota para que la haga de nuevo.
    # Vuelve a 'cargada' (o 'pendiente' si no hay documento). Su observación se conserva.
    calificadas = [a for a in _asignados_de(id_auto, id_evid) if a[4] == "revisada"]
    if not calificadas:
        print("\nNadie ha calificado esta evidencia todavía.")
        return
    opciones = [(a[0], f"{a[2].strip()} ({a[3]}) - nota {a[5]:.2f}") for a in calificadas]
    id_asignacion = ui.elegir_opcion("¿Cuál calificación vas a reabrir?", opciones)
    if id_asignacion is None:
        return
    a = next(x for x in calificadas if x[0] == id_asignacion)
    print(f"\nSe borrará la nota {a[5]:.2f} de {a[2].strip()} y la tendrá que calificar de nuevo.")
    if not _si("¿Reabrir la calificación?"):
        print("No se reabrió nada.")
        return
    try:
        cursor.execute(
            """UPDATE asignacion_evidencia
               SET estado = %s, nota = NULL, fecha_calificacion = NULL
               WHERE id_asignacion = %s AND estado = 'revisada'""",
            (_estado_inicial(id_auto, id_evid), id_asignacion)
        )
        if cursor.rowcount == 0:
            database.rollback()
            print("❌ No se pudo reabrir: la calificación ya no estaba registrada.")
            return
        database.commit()
        print("✅ Calificación reabierta: aparece de nuevo en su panel para calificar.")
    except Exception as e:
        database.rollback()
        print(f"❌ Error al reabrir: {e}")