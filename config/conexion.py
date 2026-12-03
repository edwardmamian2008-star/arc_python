# ============================================================================
# config/conexion.py  ->  CONEXIÓN A LA BASE DE DATOS
# Aquí está en un solo lugar cómo se conecta el programa a MySQL.
# Si cambia el usuario, la clave o el puerto, solo se edita este archivo.
# ============================================================================

# Librería oficial de MySQL para Python (se instala con requirements.txt)
import mysql.connector


def conectar():
    # Abre la conexión con el servidor MySQL.
    # Estos datos son los de un MySQL local (XAMPP / HeidiSQL) por defecto.
    database = mysql.connector.connect(
        host="localhost",       # el servidor está en este mismo computador
        user="root",            # usuario de MySQL
        passwd="",              # clave de MySQL (vacía en una instalación local típica)
        database="proyecto_arc",  # base de datos que se va a usar
        port=3306               # puerto estándar de MySQL
    )
    # El cursor es el "objeto que ejecuta las consultas SQL".
    # buffered=True hace que traiga todos los resultados de una vez; así se
    # evitan errores al hacer otra consulta sin haber leído la anterior completa.
    cursor = database.cursor(buffered=True)
    # Se devuelve una lista con las dos cosas:
    #   [0] = la conexión (se usa para database.commit() y guardar cambios)
    #   [1] = el cursor   (se usa para cursor.execute(...) y leer resultados)
    return [database, cursor]
