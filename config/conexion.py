# ============================================================================
# config/conexion.py  ->  CONEXIÓN A LA BASE DE DATOS
# Aquí está en un solo lugar cómo se conecta el programa a MySQL.
# Si cambia el usuario, la clave o el puerto, solo se edita este archivo.
#
# CAMBIO: ahora hay UNA SOLA conexión compartida para todo el programa.
# Antes cada archivo (calidad, evaluador, listas, usuario...) abría la suya y,
# como MySQL guarda una "foto" de los datos mientras no se haga commit, un menú
# podía quedarse viendo datos viejos que otro menú ya había cambiado.
# Los demás archivos NO se tocan: siguen llamando a conectar() igual que antes,
# pero ahora todos reciben la misma conexión y el mismo cursor.
# ============================================================================

# Librería oficial de MySQL para Python (se instala con requirements.txt)
import mysql.connector

# Aquí se guarda la conexión compartida: [conexión, cursor].
# Empieza vacía (None) y se llena la primera vez que alguien llama conectar().
_compartida = None


def conectar():
    # Devuelve la conexión compartida (la abre solo la primera vez).
    #   [0] = la conexión (se usa para database.commit() y guardar cambios)
    #   [1] = el cursor   (se usa para cursor.execute(...) y leer resultados)
    global _compartida

    # Si ya se abrió antes, se devuelve la misma para todos
    if _compartida is not None:
        return _compartida

    # Primera llamada: se abre la conexión con el servidor MySQL.
    # Estos datos son los de un MySQL local (XAMPP / HeidiSQL) por defecto.
    database = mysql.connector.connect(
        host="localhost",       # el servidor está en este mismo computador
        user="root",            # usuario de MySQL
        passwd="",              # clave de MySQL (vacía en una instalación local típica)
        database="proyecto_arc",  # base de datos que se va a usar
        port=3306,              # puerto estándar de MySQL
         collation="utf8mb4_general_ci"  # <-- LA LÍNEA MÁGICA PARA EL ERROR
    )
    # El cursor es el "objeto que ejecuta las consultas SQL".
    # buffered=True hace que traiga todos los resultados de una vez; así se
    # evitan errores al hacer otra consulta sin haber leído la anterior completa.
    cursor = database.cursor(buffered=True)

    _compartida = [database, cursor]
    return _compartida