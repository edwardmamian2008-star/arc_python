

import datetime
import config.conexion as conexion
from utils import ui 
from catalogos import listas 

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

def menu(usuario):
    while True:
        print("""
===== MENÚ ASEGURAMIENTO DE LA CALIDAD DIRECCION GENERAL =====
1 - Crear formato xlsx
2 - Listar programas de formacion(A nivel nacional)
3 - salir 
""")
        opcion = input("Elige una opcion:" ).strip()

        if opcion == "1":
            crear_formato()
        elif opcion == "2":
            listar_programas_nacionales()
        elif opcion == "3":
            print("Hasta pronto !!!")
            break
        else:
            print("Opcion no valida") 

def crear_formato():
    programas = listas.listar_programas()
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return 
def listar_programas_nacionales():
     programas = listas.listar_programas()
     id_programa = ui.elegir_opcion("Programas disponibles", programas)
     if id_programa is None:
            return 


