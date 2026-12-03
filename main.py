from usuarios.acciones import Acciones
from utils import ui


def main():
    acciones = Acciones()

    while True:
        print("""
========================================
  PROYECTO ARC - Registro Calificado
========================================
  1 - Registrarse
  2 - Iniciar sesión
  3 - Salir
""")
        opcion = input("¿Qué quieres hacer?: ").strip().lower()

        if opcion in ("1", "registrarse"):
            acciones.registrarse()
            ui.pausa()
        elif opcion in ("2", "login", "iniciar sesión", "iniciar sesion"):
            acciones.login()
        elif opcion in ("3", "salir"):
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")


if __name__ == "__main__":
    main()
