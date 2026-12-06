# ============================================================================
# usuarios/acciones.py  ->  LÓGICA DE REGISTRO E INICIO DE SESIÓN
# Es el "director de orquesta": pide los datos al usuario (usando ui y listas),
# valida reglas del negocio y usa la clase Usuario para guardar o verificar.
# Al iniciar sesión decide a qué menú mandar a la persona según su rol.
# ============================================================================
from utils import ui                       # pedir datos / barra de carga
from catalogos import listas               # listas desde la base de datos
import usuarios.usuario as modelo          # clase Usuario (modelo)
import calidad.calidad as calidad          # menú del área de Calidad
import evaluador.evaluador as evaluador    # menú del evaluador
import calidad_dir_general.calidad_general as calidad_general  # menú de Aseguramiento dirección general
import calidad.reparto as reparto  # asignación automática al registrarse / entrar


# Roles que usan el menú de Calidad (con el nombre exacto de tu base de datos)
# Es un set (conjunto): sirve para preguntar rápido "¿este rol está aquí?".
# OJO: los nombres deben ser idénticos a los de la tabla `rol`, si no, no coinciden.
# Por ahora SOLO Aseguramiento usa el menú de Calidad. Los otros 21 roles entran
# directo al panel del evaluador (incluidos Dinamizador Planeación y Dinamizador SIGA,
# que antes iban a Calidad). Aseguramiento también puede calificar sus evidencias
# desde su menú ("Calificar mis evidencias").
ROLES_CALIDAD = {
    "Profesional Aseguramiento de la Calidad",
}

# Rol de Aseguramiento de la Calidad a nivel nacional (dirección general).
# Tiene su propio menú y NO comparte el de Calidad normal.
ROL_GENERAL = "Aseguramiento direccion general"

# Cuántas veces se puede fallar el login antes de bloquear
MAX_INTENTOS = 3


class Acciones:

    def registrarse(self):
        # Flujo completo de registro. Devuelve True si se registró y False si
        # algo falló o se canceló (para que login() sepa qué pasó).
        print("\n===== REGISTRO DE USUARIO =====\n")

        # --- Datos básicos (cada función repite la pregunta hasta que sea válida) ---
        nombres = ui.pedir_texto("Ingresa tu nombre")
        apellidos = ui.pedir_texto("Ingresa tus apellidos")
        email = ui.pedir_email()
        password = ui.pedir_clave("Digita tu contraseña", confirmar=True)

        # Tipo de documento
        tipos = listas.listar_tipos_documento()
        id_tipo = ui.elegir_opcion("Tipos de documento", tipos)
        # None = la lista vino vacía (la tabla tipo_documento no existe o no tiene datos)
        if id_tipo is None:
            print("  No se pudo elegir tipo de documento. Corre migracion_tipo_documento.sql")
            return False
        numero_doc = ui.pedir_texto("Número de documento")

        # Regional → Centro
        # Primero se elige la regional y con ese id se cargan SOLO sus centros
        regionales = listas.listar_regionales()
        id_regional = ui.elegir_opcion("Regionales", regionales)
        if id_regional is None:
            return False

        centros = listas.listar_centros_por_regional(id_regional)
        id_centro = ui.elegir_opcion("Centros de esa regional", centros)
        if id_centro is None:
            print("  Esa regional no tiene centros.")
            return False

        # Rol
        roles = listas.listar_roles()
        id_rol = ui.elegir_opcion("Roles", roles)
        if id_rol is None:
            return False

        # --- VALIDACIÓN DE CORREO PARA CALIDAD ---
        # Regla de negocio: los roles de Calidad solo pueden registrarse con
        # correo institucional del SENA (así nadie se hace pasar por Calidad).
        nombre_rol_elegido = listas.nombre_del_rol(id_rol)
        
        if nombre_rol_elegido in ROLES_CALIDAD or nombre_rol_elegido == ROL_GENERAL:
            # endswith() revisa cómo termina el correo
            if not (email.endswith("@sena.edu.co") or email.endswith("@soy.sena.edu.co")):
                print("\n❌ ERROR: Los roles de Aseguramiento/Calidad solo pueden registrarse con correos @sena.edu.co o @soy.sena.edu.co")
                print("Por favor, intenta de nuevo con un correo institucional o elige otro rol.")
                return False
        # -----------------------------------------

        ui.barra_carga("Registrando usuario")

        # Se arma el objeto Usuario con todos los datos y se guarda en la BD
        usuario = modelo.Usuario(
            nombres, apellidos, email, password,
            id_centro, id_rol, id_tipo, numero_doc
        )
        resultado = usuario.registrar()

        # registrar() devuelve [filas_insertadas, usuario]; >= 1 significa que sí se guardó
        if resultado[0] >= 1:
            print(f"\nPerfecto {nombres}, te registraste con el email {email}")
            # Si hay autoevaluaciones abiertas en su centro, se le asignan
            # las evidencias que le correspondan según su rol (sin sobrecargar).
            nuevas = reparto.sincronizar_centro(id_centro)
            if nuevas:
                print(f"   → Se te asignaron {nuevas} evidencias automáticamente.")
            return True

        print("\nNo se pudo completar el registro.")
        return False


    def login(self):
        # Inicio de sesión con máximo MAX_INTENTOS (3) intentos.
        print("\n===== INICIO DE SESIÓN =====\n")

        for intento in range(1, MAX_INTENTOS + 1):
            email = ui.pedir_email()
            password = ui.pedir_clave("Digita tu contraseña")

            # Usuario "incompleto": solo con email y clave, lo justo para verificar
            usuario = modelo.Usuario(email=email, password=password)

            # Paso 1: ¿el correo existe? Si no, se ofrece registrarse
            if not usuario.existe():
                print(f"\nEse email no está registrado. Intento {intento} de {MAX_INTENTOS}")
                seguir = input("¿Quieres registrarte ahora? (si/no): ").strip().lower()
                if seguir == "si":
                    if self.registrarse():
                        print("\nAhora inicia sesión con tu cuenta nueva.\n")
                        # continue salta al siguiente intento (pide email y clave otra vez)
                        continue
                    # Si el registro falló o se canceló, se sale del login
                    return
                continue

            # Paso 2: el correo existe, ahora se valida la contraseña
            ui.barra_carga("Verificando credenciales")
            datos = usuario.identificar()

            # None = el correo existe pero la clave no coincide
            if datos is None:
                print(f"\nContraseña incorrecta. Intento {intento} de {MAX_INTENTOS}\n")
                continue

            # Login correcto: se saluda con los datos que devolvió identificar()
            print(f"\nBienvenid@ {datos['nombres']} ({datos['nombre_rol']})")
            print(f"Ingreso registrado el {datos['fecha']}")

            rol = datos["nombre_rol"]

            # Antes de abrir el menú: completar asignaciones pendientes del centro.
            # Si se registró alguien más o se creó una autoevaluación, aquí se reparte.
            # No interrumpe el login si falla (sincronizar_centro ya traga el error).
            reparto.sincronizar_centro(datos["id_centro"])

            # --- LÓGICA DE MENÚS ---
            # El rol decide qué ve la persona:
            if rol == ROL_GENERAL:
                # Aseguramiento dirección general: menú nacional aparte
                calidad_general.menu(datos)
            elif rol in ROLES_CALIDAD:
                # Si está en la lista de Calidad, va a calidad
                calidad.menu(datos)
            else:
                # Si NO es de Calidad (es Instructor, Aprendiz, SENNOVA, Subdirector, etc.)
                # Lo mandamos directo al menú de Evaluador.
                evaluador.menu(datos)
            # Al volver del menú (cuando la persona sale) se termina el login
            return

        # Solo se llega aquí si se gastaron los 3 intentos sin entrar
        print("\nDemasiados intentos fallidos. Vuelve más tarde.")