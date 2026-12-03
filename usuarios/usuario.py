import datetime
import hashlib
import config.conexion as conexion

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


class Usuario:

    def __init__(self, nombres="", apellidos="", email="", password="",
                 id_centro=0, id_rol=0, id_tipo_documento=0, numero_documento=""):
        self.nombres = nombres
        self.apellidos = apellidos
        self.email = email
        self.password = password
        self.id_centro = id_centro
        self.id_rol = id_rol
        self.id_tipo_documento = id_tipo_documento
        self.numero_documento = numero_documento


    def registrar(self):
        fecha = datetime.date.today()
        cifrado = hashlib.sha256()
        cifrado.update(self.password.encode("utf8"))

        sql = """INSERT INTO usuario
                 (nombres_usuario, apellidos_usuario,
                  id_tipo_documentoFK, numero_documento,
                  email_usuario, password_usuario, fecha_usuario,
                  id_centro_formacionFK, id_rolFK)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        datos = (
            self.nombres, self.apellidos,
            self.id_tipo_documento or None,
            self.numero_documento or None,
            self.email, cifrado.hexdigest(), fecha,
            self.id_centro, self.id_rol
        )

        try:
            cursor.execute(sql, datos)
            database.commit()
            return [cursor.rowcount, self]
        except Exception as e:
            print("  Error al registrar:", e)
            return [0, self]


    def existe(self):
        cursor.execute(
            "SELECT id_usuario FROM usuario WHERE email_usuario = %s",
            (self.email,)
        )
        return cursor.fetchone() is not None


    def identificar(self):
        """Devuelve dict con campos claros (no depende del orden de columnas)."""
        cifrado = hashlib.sha256()
        cifrado.update(self.password.encode("utf8"))

        sql = """SELECT
                    u.id_usuario,
                    u.nombres_usuario,
                    u.apellidos_usuario,
                    u.email_usuario,
                    u.fecha_usuario,
                    u.id_centro_formacionFK,
                    u.id_rolFK,
                    r.nombre_rol
                 FROM usuario u
                 INNER JOIN rol r ON u.id_rolFK = r.id_rol
                 WHERE u.email_usuario = %s AND u.password_usuario = %s"""
        cursor.execute(sql, (self.email, cifrado.hexdigest()))
        fila = cursor.fetchone()
        if fila is None:
            return None

        return {
            "id": fila[0],
            "nombres": fila[1],
            "apellidos": fila[2],
            "email": fila[3],
            "fecha": fila[4],
            "id_centro": fila[5],
            "id_rol": fila[6],
            "nombre_rol": fila[7],
        }
