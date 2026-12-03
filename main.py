# ============================================================================
# main.py  ->  PUNTO DE ENTRADA DEL PROGRAMA
# Es el archivo que se ejecuta con:  python main.py
# Muestra el menú principal (registrarse / iniciar sesión / salir) y, según la
# opción, llama a los métodos de la clase Acciones.
# ============================================================================

# Acciones: clase que contiene registrarse() y login()
from usuarios.acciones import Acciones
# ui: funciones de ayuda para la consola (aquí solo se usa ui.pausa())
from utils import ui


def main():
    # Se crea un objeto de la clase Acciones para poder usar sus métodos
    acciones = Acciones()

    # Bucle infinito: el menú se repite hasta que el usuario elija salir (break)
    while True:
        # Se imprime el menú principal (el texto entre triple comilla respeta los saltos de línea)
        print("""
========================================
  PROYECTO ARC - Registro Calificado
========================================
  1 - Registrarse
  2 - Iniciar sesión
  3 - Salir
""")
        # input() lee lo que escribe el usuario;
        # strip() quita espacios sobrantes y lower() lo pasa a minúsculas,
        # así "Login", " LOGIN " y "login" valen lo mismo
        opcion = input("¿Qué quieres hacer?: ").strip().lower()

        # Se acepta el número o la palabra (tupla con las variantes válidas)
        if opcion in ("1", "registrarse"):
            acciones.registrarse()
            # Pausa para que el usuario alcance a leer el mensaje antes de volver al menú
            ui.pausa()
        elif opcion in ("2", "login", "iniciar sesión", "iniciar sesion"):
            # login() se encarga de validar y de abrir el menú según el rol
            acciones.login()
        elif opcion in ("3", "salir"):
            print("Hasta pronto")
            # break rompe el while True y el programa termina
            break
        else:
            # Cualquier otra cosa: se avisa y el bucle vuelve a mostrar el menú
            print("Opción no válida")


# Esta condición es verdadera solo cuando el archivo se ejecuta directamente
# (python main.py). Si otro archivo lo importara, main() NO se ejecutaría solo.
if __name__ == "__main__":
    main()
