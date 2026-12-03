# ============================================================================
# usuarios/usuario.py  ->  MODELO DE USUARIO (acceso a la tabla `usuario`)
# La clase Usuario representa a una persona y sabe hablar con la base de datos:
#   registrar()  -> guardarla (INSERT)
#   existe()     -> saber si su correo ya está registrado
#   identificar() -> validar correo + contraseña (login)
# ============================================================================
import datetime   # para la fecha de registro
import hashlib    # para cifrar la contraseña (SHA-256)
import config.conexion as conexion

# Conexión propia de este archivo (se abre al importarlo)
connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


class Usuario:

    def __init__(self, nombres="", apellidos="", email="", password="",
                 id_centro=0, id_rol=0, id_tipo_documento=0, numero_documento=""):
        # Constructor: guarda los datos en el objeto. Todos tienen valor por
        # defecto, por eso se puede crear un Usuario solo con email y password
        # (como se hace en el login).
        self.nombres = nombres
        self.apellidos = apellidos
        self.email = email
        self.password = password          # aquí va EN TEXTO PLANO; se cifra al guardar/comparar
        self.id_centro = id_centro
        self.id_rol = id_rol
        self.id_tipo_documento = id_tipo_documento
        self.numero_documento = numero_documento


    def registrar(self):
        # Inserta el usuario nuevo en la base de datos.
        fecha = datetime.date.today()

        # Cifrado de la contraseña: nunca se guarda la clave real, sino su "huella"
        # SHA-256 (64 caracteres hexadecimales). Siempre da el mismo resultado
        # para la misma clave, y eso permite compararla después en el login.
        cifrado = hashlib.sha256()
        cifrado.update(self.password.encode("utf8"))

        # Los %s son marcadores: los valores se pasan aparte en "datos".
        # Es la forma segura de enviar datos a MySQL (evita inyección SQL).
        sql = """INSERT INTO usuario
                 (nombres_usuario, apellidos_usuario,
                  id_tipo_documentoFK, numero_documento,
                  email_usuario, password_usuario, fecha_usuario,
                  id_centro_formacionFK, id_rolFK)
                 VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        # El ORDEN de esta tupla debe coincidir con el orden de las columnas de arriba
        datos = (
            self.nombres, self.apellidos,
            # "x or None": si es 0 o vacío, se guarda NULL en lugar de 0 / ""
            self.id_tipo_documento or None,
            self.numero_documento or None,
            self.email, cifrado.hexdigest(), fecha,   # hexdigest() = la clave cifrada en texto
            self.id_centro, self.id_rol
        )

        try:
            cursor.execute(sql, datos)
            # commit() es lo que realmente GUARDA el cambio en la base de datos
            database.commit()
            # rowcount = cuántas filas se insertaron (1 si salió bien).
            # Devuelve [filas, objeto] para que quien llame revise si funcionó.
            return [cursor.rowcount, self]
        except Exception as e:
            # Por ejemplo: correo duplicado o un id de centro/rol que no existe
            print("  Error al registrar:", e)
            return [0, self]


    def existe(self):
        # Revisa si ya hay un usuario con ese correo. Devuelve True o False.
        cursor.execute(
            "SELECT id_usuario FROM usuario WHERE email_usuario = %s",
            (self.email,)
        )
        # fetchone() devuelve None si no encontró nada
        return cursor.fetchone() is not None


    def identificar(self):
        """Devuelve dict con campos claros (no depende del orden de columnas)."""
        # LOGIN: busca un usuario cuyo correo Y contraseña cifrada coincidan.
        # Se cifra la clave escrita con el mismo método y se compara con la
        # guardada en la base (las claves nunca se comparan en texto plano).
        cifrado = hashlib.sha256()
        cifrado.update(self.password.encode("utf8"))

        # INNER JOIN con rol para traer también el NOMBRE del rol
        # (el menú que se abre depende de él)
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
        # Sin coincidencia -> credenciales incorrectas
        if fila is None:
            return None

        # Se convierte la fila (tupla) en un diccionario con nombres claros,
        # para usar datos["nombres"] en vez de fila[1] en el resto del programa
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
