"""Listas que se leen de la base de datos para los formularios."""
# ============================================================================
# catalogos/listas.py  ->  CONSULTAS DE LISTAS (CATÁLOGOS)
# Cada función hace un SELECT y devuelve una lista de tuplas (id, texto),
# que es justo el formato que necesita ui.elegir_opcion() para armar el menú.
# ============================================================================
import config.conexion as conexion

# Al importar este archivo se abre UNA conexión que se reutiliza en todas las
# funciones de abajo.
connect = conexion.conectar()
database = connect[0]   # la conexión
cursor = connect[1]     # el cursor para ejecutar consultas


def listar_regionales():
    # Todas las regionales ordenadas alfabéticamente (para el filtro del registro)
    cursor.execute(
        "SELECT id_regional, nombre_regional FROM regional ORDER BY nombre_regional"
    )
    # fetchall() trae todas las filas; se arma una lista de tuplas (id, nombre)
    return [(r[0], r[1]) for r in cursor.fetchall()]


def listar_centros_por_regional(id_regional):
    # Centros de formación de UNA regional (filtro Regional -> Centro).
    # CONCAT arma el texto "[9113] Centro Agropecuario" (código + nombre).
    # El %s es un parámetro: MySQL lo reemplaza de forma segura con id_regional
    # (así se evita la inyección SQL).
    cursor.execute(
        """SELECT id_centro_formacion,
                  CONCAT('[', codigo_centro_formacion, '] ', nombre_centro_formacion)
           FROM centro_formacion
           WHERE id_regionalFK = %s
           ORDER BY nombre_centro_formacion""",
        (id_regional,)  # la coma es obligatoria: así Python lo reconoce como tupla de 1 elemento
    )
    return [(c[0], c[1]) for c in cursor.fetchall()]


def listar_tipos_documento():
    # Tipos de documento (CC, TI, CE...). Viene de la tabla creada con
    # migracion_tipo_documento.sql. El texto se muestra como "CC - Cédula de Ciudadanía".
    cursor.execute(
        "SELECT id_tipo_documento, codigo, nombre FROM tipo_documento ORDER BY id_tipo_documento"
    )
    return [(t[0], f"{t[1]} - {t[2]}") for t in cursor.fetchall()]


def listar_roles():
    # Todos los roles, para que la persona elija el suyo al registrarse
    cursor.execute("SELECT id_rol, nombre_rol FROM rol ORDER BY id_rol")
    return [(r[0], r[1]) for r in cursor.fetchall()]


def listar_programas(limite=500, id_centro=None):
    # Programas de formación, en orden alfabético.
    #   id_centro=None -> todos los del país (lo usa el rol de dirección general)
    #   id_centro=N    -> solo los de ESE centro (lo usa Calidad de cada centro)
    if id_centro is None:
        cursor.execute(
            "SELECT id_programa, nombre_programa FROM programa ORDER BY nombre_programa LIMIT %s",
            (limite,)
        )
    else:
        cursor.execute(
            """SELECT id_programa, nombre_programa FROM programa
               WHERE id_centro_formacionFK = %s
               ORDER BY nombre_programa LIMIT %s""",
            (id_centro, limite)
        )
    return [(p[0], p[1]) for p in cursor.fetchall()]

def listar_condiciones():
    # Las 9 condiciones del registro calificado, mostradas como "(1) Denominación"
    cursor.execute(
        """SELECT id_condicion,
                  CONCAT('(', numero_condicion, ') ', nombre_condicion)
           FROM condicion
           ORDER BY numero_condicion"""
    )
    return [(c[0], c[1]) for c in cursor.fetchall()]


def nombre_del_rol(id_rol):
    # Devuelve el NOMBRE de un rol a partir de su id.
    # Se usa en el registro para saber si el rol elegido es de Calidad.
    cursor.execute("SELECT nombre_rol FROM rol WHERE id_rol = %s", (id_rol,))
    # fetchone() trae una sola fila (o None si no existe)
    fila = cursor.fetchone()
    return fila[0] if fila else None