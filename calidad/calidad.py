# ============================================================================
# calidad/calidad.py  ->  MENÚ DE ASEGURAMIENTO DE LA CALIDAD
# ============================================================================
import calidad.registros as registros
import calidad.evidencias as evidencias
import calidad.asignaciones as asignaciones
import calidad.ajustes as ajustes
from utils import ui

def menu(usuario):
    # Alertas de renovación al entrar
    registros.mostrar_alertas_renovacion(usuario)

    while True:
        print("""
===== MENÚ ASEGURAMIENTO DE LA CALIDAD =====
  1 - Agregar Registro Calificado (automático)
  2 - Consultar Registro Calificado
  3 - Subir evidencias
  4 - Ver evidencias documentales
  5 - Asignar evidencia a un usuario
  6 - Gestionar asignaciones
  7 - Ajustar fechas de autoevaluación
  8 - Alertas de renovación
  9 - Salir
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            registros.agregar_registro_calificado(usuario)
        elif opcion == "2":
            registros.consultar_registro_calificado(usuario)
        elif opcion == "3":
            evidencias.subir_evidencias(usuario)
        elif opcion == "4":
            evidencias.ver_evidencias_documentales(usuario)
        elif opcion == "5":
            asignaciones.asignar_evidencia_a_usuario(usuario)
        elif opcion == "6":
            asignaciones.gestionar_asignaciones(usuario)
        elif opcion == "7":
            ajustes.ajustar_fecha_autoevaluacion(usuario)
        elif opcion == "8":
            if registros.mostrar_alertas_renovacion(usuario) == 0:
                print("\nNo tienes alertas de renovación pendientes.")
            ui.pausa()
        elif opcion == "9":
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")