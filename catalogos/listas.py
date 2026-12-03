"""Listas que se leen de la base de datos para los formularios."""
import config.conexion as conexion

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def listar_regionales():
    cursor.execute(
        "SELECT id_regional, nombre_regional FROM regional ORDER BY nombre_regional"
    )
    return [(r[0], r[1]) for r in cursor.fetchall()]


def listar_centros_por_regional(id_regional):
    cursor.execute(
        """SELECT id_centro_formacion,
                  CONCAT('[', codigo_centro_formacion, '] ', nombre_centro_formacion)
           FROM centro_formacion
           WHERE id_regionalFK = %s
           ORDER BY nombre_centro_formacion""",
        (id_regional,)
    )
    return [(c[0], c[1]) for c in cursor.fetchall()]


def listar_tipos_documento():
    cursor.execute(
        "SELECT id_tipo_documento, codigo, nombre FROM tipo_documento ORDER BY id_tipo_documento"
    )
    return [(t[0], f"{t[1]} - {t[2]}") for t in cursor.fetchall()]


def listar_roles():
    cursor.execute("SELECT id_rol, nombre_rol FROM rol ORDER BY id_rol")
    return [(r[0], r[1]) for r in cursor.fetchall()]


def listar_programas(limite=50):
    cursor.execute(
        "SELECT id_programa, nombre_programa FROM programa ORDER BY nombre_programa LIMIT %s",
        (limite,)
    )
    return [(p[0], p[1]) for p in cursor.fetchall()]


def listar_condiciones():
    cursor.execute(
        """SELECT id_condicion,
                  CONCAT('(', numero_condicion, ') ', nombre_condicion)
           FROM condicion
           ORDER BY numero_condicion"""
    )
    return [(c[0], c[1]) for c in cursor.fetchall()]


def nombre_del_rol(id_rol):
    cursor.execute("SELECT nombre_rol FROM rol WHERE id_rol = %s", (id_rol,))
    fila = cursor.fetchone()
    return fila[0] if fila else None
