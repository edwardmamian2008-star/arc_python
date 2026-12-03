from utils import ui
from catalogos import listas
import usuarios.usuario as modelo
import calidad.calidad as calidad
import evaluador.evaluador as evaluador


# Roles exclusivos de Calidad (con el nombre exacto de tu base de datos)
ROLES_CALIDAD = {
    "Profesional Aseguramiento de la Calidad",
    "Dinamizador Planeación",
    "Dinamizador SIGA",
}

MAX_INTENTOS = 3


class Acciones:

    def registrarse(self):
        print("\n===== REGISTRO DE USUARIO =====\n")

        nombres = ui.pedir_texto("Ingresa tu nombre")
        apellidos = ui.pedir_texto("Ingresa tus apellidos")
        email = ui.pedir_email()
        password = ui.pedir_clave("Digita tu contraseña", confirmar=True)

        # Tipo de documento
        tipos = listas.listar_tipos_documento()
        id_tipo = ui.elegir_opcion("Tipos de documento", tipos)
        if id_tipo is None:
            print("  No se pudo elegir tipo de documento. Corre migracion_tipo_documento.sql")
            return False
        numero_doc = ui.pedir_texto("Número de documento")

        # Regional → Centro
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
        nombre_rol_elegido = listas.nombre_del_rol(id_rol)
        
        if nombre_rol_elegido in ROLES_CALIDAD:
            if not (email.endswith("@sena.edu.co") or email.endswith("@soy.sena.edu.co")):
                print("\n❌ ERROR: Los roles de Aseguramiento/Calidad solo pueden registrarse con correos @sena.edu.co o @soy.sena.edu.co")
                print("Por favor, intenta de nuevo con un correo institucional o elige otro rol.")
                return False
        # -----------------------------------------

        ui.barra_carga("Registrando usuario")

        usuario = modelo.Usuario(
            nombres, apellidos, email, password,
            id_centro, id_rol, id_tipo, numero_doc
        )
        resultado = usuario.registrar()

        if resultado[0] >= 1:
            print(f"\nPerfecto {nombres}, te registraste con el email {email}")
            return True

        print("\nNo se pudo completar el registro.")
        return False


    def login(self):
        print("\n===== INICIO DE SESIÓN =====\n")

        for intento in range(1, MAX_INTENTOS + 1):
            email = ui.pedir_email()
            password = ui.pedir_clave("Digita tu contraseña")

            usuario = modelo.Usuario(email=email, password=password)

            if not usuario.existe():
                print(f"\nEse email no está registrado. Intento {intento} de {MAX_INTENTOS}")
                seguir = input("¿Quieres registrarte ahora? (si/no): ").strip().lower()
                if seguir == "si":
                    if self.registrarse():
                        print("\nAhora inicia sesión con tu cuenta nueva.\n")
                        continue
                    return
                continue

            ui.barra_carga("Verificando credenciales")
            datos = usuario.identificar()

            if datos is None:
                print(f"\nContraseña incorrecta. Intento {intento} de {MAX_INTENTOS}\n")
                continue

            print(f"\nBienvenid@ {datos['nombres']} ({datos['nombre_rol']})")
            print(f"Ingreso registrado el {datos['fecha']}")

            rol = datos["nombre_rol"]
            
            # --- LÓGICA DE MENÚS ---
            if rol in ROLES_CALIDAD:
                # Si está en la lista de Calidad, va a calidad
                calidad.menu(datos)
            else:
                # Si NO es de Calidad (es Instructor, Aprendiz, SENNOVA, Subdirector, etc.)
                # Lo mandamos directo al menú de Evaluador.
                evaluador.menu(datos)
            return

        print("\nDemasiados intentos fallidos. Vuelve más tarde.")
