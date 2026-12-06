# ============================================================================
# calidad/reparto.py  ->  ASIGNACIÓN AUTOMÁTICA DE EVALUADORES ("el reparto")
#
# Idea: Calidad NO elige a quién se le asigna cada evidencia. El sistema reparte
# solo, según el ROL, entre las personas registradas en el centro:
#
#   - Cada evidencia tiene sus roles (tabla autoevaluacion_evidencia_rol, copia de
#     la plantilla evidencia_rol para ESA autoevaluación).
#   - Cada rol tiene un número de EVALUADORES POR EVIDENCIA: cuántas personas de ese
#     rol califican cada evidencia (rol.evaluadores_por_evidencia; vacío = todas).
#   - El sistema escoge, para cada evidencia y rol, a las personas del rol con MENOS
#     CARGA (menos evidencias asignadas), así nadie recibe demasiadas.
#   - Las asignaciones se guardan en asignacion_evidencia (id_usuario_asignaFK vacío =
#     la hizo el sistema).
#
# sincronizar_asignaciones se puede correr cuantas veces sea: solo CREA lo que falta
# (no repite ni reordena lo ya repartido). Se llama: al crear una autoevaluación, cuando
# se registra un usuario y cuando un evaluador entra a su panel.
# ============================================================================
import config.conexion as conexion

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def copiar_roles(id_auto):
    # Copia a la autoevaluación los roles de cada evidencia (plantilla evidencia_rol)
    # con su número de evaluadores (rol.evaluadores_por_evidencia).
    # INSERT IGNORE: si una fila ya existe (llave única) no la duplica.
    # NO hace commit.
    cursor.execute(
        """INSERT IGNORE INTO autoevaluacion_evidencia_rol
           (id_autoevaluacionFK, id_evidenciaFK, id_rolFK, orden_rol, evaluadores)
           SELECT %s, er.id_evidenciaFK, er.id_rolFK, er.orden_rol, r.evaluadores_por_evidencia
           FROM evidencia_rol er
           INNER JOIN rol r ON r.id_rol = er.id_rolFK""",
        (id_auto,)
    )


def sincronizar_asignaciones(id_auto):
    # Crea las asignaciones que FALTAN en una autoevaluación abierta (en_curso).
    # Devuelve cuántas asignaciones nuevas creó. NO hace commit (lo hace quien la llama).

    # 1) Solo se reparte en autoevaluaciones abiertas; se necesita el centro del programa
    cursor.execute(
        """SELECT au.estado_autoevaluacion, p.id_centro_formacionFK
           FROM autoevaluacion au
           INNER JOIN registro_calificado rc ON rc.id_registro_calificado = au.id_registro_calificadoFK
           INNER JOIN programa p ON p.id_programa = rc.id_programaFK
           WHERE au.id_autoevaluacion = %s""",
        (id_auto,)
    )
    fila = cursor.fetchone()
    if not fila or fila[0] != "en_curso":
        return 0
    id_centro = fila[1]

    # 2) Reglas: qué rol califica cada evidencia y cuántas personas (None = todas).
    # Si por algún motivo la autoevaluación no tiene su copia de roles, se crea ahora.
    cursor.execute(
        "SELECT COUNT(*) FROM autoevaluacion_evidencia_rol WHERE id_autoevaluacionFK = %s",
        (id_auto,)
    )
    if cursor.fetchone()[0] == 0:
        copiar_roles(id_auto)
    cursor.execute(
        """SELECT id_evidenciaFK, id_rolFK, evaluadores
           FROM autoevaluacion_evidencia_rol
           WHERE id_autoevaluacionFK = %s
           ORDER BY id_evidenciaFK, orden_rol""",
        (id_auto,)
    )
    reglas = cursor.fetchall()
    if not reglas:
        return 0

    # 3) Personas registradas en el centro, agrupadas por rol
    cursor.execute(
        "SELECT id_usuario, id_rolFK FROM usuario WHERE id_centro_formacionFK = %s ORDER BY id_usuario",
        (id_centro,)
    )
    por_rol = {}
    for id_usuario, id_rol in cursor.fetchall():
        por_rol.setdefault(id_rol, []).append(id_usuario)

    # 4) CARGA de cada persona = evidencias que ya tiene asignadas en autoevaluaciones
    # abiertas. Con esto se reparte parejo: se prefiere a quien tiene menos.
    carga = {u: 0 for lista in por_rol.values() for u in lista}
    cursor.execute(
        """SELECT a.id_usuarioFK, COUNT(*)
           FROM asignacion_evidencia a
           INNER JOIN autoevaluacion au ON au.id_autoevaluacion = a.id_autoevaluacionFK
           WHERE au.estado_autoevaluacion = 'en_curso'
           GROUP BY a.id_usuarioFK"""
    )
    for id_usuario, cantidad in cursor.fetchall():
        if id_usuario in carga:
            carga[id_usuario] = cantidad

    # 5) Lo que ya está asignado y lo que Calidad EXCLUYÓ en esta autoevaluación
    cursor.execute(
        "SELECT id_evidenciaFK, id_usuarioFK FROM asignacion_evidencia WHERE id_autoevaluacionFK = %s",
        (id_auto,)
    )
    asignados = {}
    for id_evid, id_usuario in cursor.fetchall():
        asignados.setdefault(id_evid, set()).add(id_usuario)
    cursor.execute(
        "SELECT id_evidenciaFK, id_usuarioFK FROM asignacion_excluida WHERE id_autoevaluacionFK = %s",
        (id_auto,)
    )
    excluidos = {}
    for id_evid, id_usuario in cursor.fetchall():
        excluidos.setdefault(id_evid, set()).add(id_usuario)

    # 6) Evidencias que ya tienen documento (la asignación nace 'cargada' en vez de 'pendiente')
    cursor.execute(
        "SELECT DISTINCT id_evidenciaFK FROM evidencia_documental WHERE id_autoevaluacionFK = %s",
        (id_auto,)
    )
    con_documento = {f[0] for f in cursor.fetchall()}

    # 7) EL REPARTO: para cada evidencia y rol se completan los evaluadores que falten
    nuevas = 0
    for id_evid, id_rol, evaluadores in reglas:
        personas_del_rol = por_rol.get(id_rol, [])
        ya = asignados.setdefault(id_evid, set())
        # cuántas personas de ESTE rol ya tienen esta evidencia
        ya_del_rol = sum(1 for u in personas_del_rol if u in ya)
        # candidatos: del rol, sin la evidencia y no excluidos por Calidad
        libres = [u for u in personas_del_rol
                  if u not in ya and u not in excluidos.get(id_evid, set())]
        # evaluadores None = "todas las registradas"; si no, se completan hasta el número
        faltan = len(libres) if evaluadores is None else evaluadores - ya_del_rol
        if faltan <= 0:
            continue
        # los de menos carga primero (y el id para desempatar de forma estable)
        libres.sort(key=lambda u: (carga[u], u))
        for id_usuario in libres[:faltan]:
            cursor.execute(
                """INSERT INTO asignacion_evidencia
                   (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK, id_usuario_asignaFK, estado)
                   VALUES (%s, %s, %s, NULL, %s)""",
                (id_auto, id_evid, id_usuario, "cargada" if id_evid in con_documento else "pendiente")
            )
            ya.add(id_usuario)
            carga[id_usuario] += 1
            nuevas += 1
    return nuevas


def sincronizar_centro(id_centro):
    # Reparte en TODAS las autoevaluaciones abiertas de los programas de un centro.
    # Es la que se llama al registrarse un usuario o al entrar un evaluador. Hace su
    # propio commit y NUNCA lanza error (si falla, avisa y deja seguir): no debe
    # impedir un registro ni un inicio de sesión.
    try:
        cursor.execute(
            """SELECT au.id_autoevaluacion
               FROM autoevaluacion au
               INNER JOIN registro_calificado rc ON rc.id_registro_calificado = au.id_registro_calificadoFK
               INNER JOIN programa p ON p.id_programa = rc.id_programaFK
               WHERE p.id_centro_formacionFK = %s AND au.estado_autoevaluacion = 'en_curso'""",
            (id_centro,)
        )
        ids = [f[0] for f in cursor.fetchall()]
        total = 0
        for id_auto in ids:
            total += sincronizar_asignaciones(id_auto)
        database.commit()
        return total
    except Exception as e:
        database.rollback()
        print(f"⚠️  No se pudo actualizar la asignación automática: {e}")
        return 0


def resumen_reparto(id_auto):
    # Cómo va el reparto, por rol. Devuelve una lista de tuplas, una por rol:
    #   (nombre_rol, personas_registradas, evidencias, evidencias_completas, evidencias_sin_nadie)
    # "completas" = la evidencia ya tiene todos los evaluadores que pide su rol.
    # "sin_nadie" = la evidencia no tiene a nadie de ese rol (nadie registrado, por ejemplo).
    cursor.execute(
        """SELECT p.id_centro_formacionFK
           FROM autoevaluacion au
           INNER JOIN registro_calificado rc ON rc.id_registro_calificado = au.id_registro_calificadoFK
           INNER JOIN programa p ON p.id_programa = rc.id_programaFK
           WHERE au.id_autoevaluacion = %s""",
        (id_auto,)
    )
    id_centro = cursor.fetchone()[0]

    cursor.execute(
        """SELECT s.id_evidenciaFK, s.id_rolFK, s.evaluadores, r.nombre_rol
           FROM autoevaluacion_evidencia_rol s
           INNER JOIN rol r ON r.id_rol = s.id_rolFK
           WHERE s.id_autoevaluacionFK = %s""",
        (id_auto,)
    )
    reglas = cursor.fetchall()

    cursor.execute(
        "SELECT id_rolFK, COUNT(*) FROM usuario WHERE id_centro_formacionFK = %s GROUP BY id_rolFK",
        (id_centro,)
    )
    personas = {f[0]: f[1] for f in cursor.fetchall()}

    cursor.execute(
        """SELECT a.id_evidenciaFK, u.id_rolFK, COUNT(*)
           FROM asignacion_evidencia a
           INNER JOIN usuario u ON u.id_usuario = a.id_usuarioFK
           WHERE a.id_autoevaluacionFK = %s
           GROUP BY a.id_evidenciaFK, u.id_rolFK""",
        (id_auto,)
    )
    asignadas = {(f[0], f[1]): f[2] for f in cursor.fetchall()}

    por_rol = {}
    for id_evid, id_rol, evaluadores, nombre_rol in reglas:
        d = por_rol.setdefault(id_rol, {"nombre": nombre_rol, "evid": 0, "ok": 0, "nadie": 0})
        d["evid"] += 1
        n = asignadas.get((id_evid, id_rol), 0)
        pedidos = personas.get(id_rol, 0) if evaluadores is None else evaluadores
        if n == 0:
            d["nadie"] += 1
        if n > 0 and n >= pedidos:
            d["ok"] += 1
    return sorted(
        [(d["nombre"], personas.get(rol, 0), d["evid"], d["ok"], d["nadie"]) for rol, d in por_rol.items()],
        key=lambda t: t[0]
    )


def carga_evaluadores(id_auto):
    # Qué le tocó a cada persona en esta autoevaluación.
    # Devuelve (nombre, apellidos, nombre_rol, asignadas, calificadas) ordenado por rol y nombre.
    cursor.execute(
        """SELECT u.nombres_usuario, u.apellidos_usuario, r.nombre_rol,
                  COUNT(*), SUM(a.estado = 'revisada')
           FROM asignacion_evidencia a
           INNER JOIN usuario u ON u.id_usuario = a.id_usuarioFK
           INNER JOIN rol r ON r.id_rol = u.id_rolFK
           WHERE a.id_autoevaluacionFK = %s
           GROUP BY u.id_usuario, u.nombres_usuario, u.apellidos_usuario, r.nombre_rol
           ORDER BY r.nombre_rol, u.nombres_usuario""",
        (id_auto,)
    )
    return [(f[0], f[1], f[2], int(f[3] or 0), int(f[4] or 0)) for f in cursor.fetchall()]