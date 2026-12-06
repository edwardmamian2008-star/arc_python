# ============================================================================
# calidad/calidad.py  ->  MENÚ DE ASEGURAMIENTO DE LA CALIDAD
# ============================================================================
import calidad.registros as registros
import calidad.evidencias as evidencias
import calidad.asignaciones as asignaciones
# Submenú: ver, notas, crear, cerrar, renombrar y ajustar fechas de autoevaluaciones
import calidad.gestion_autoevaluaciones as gestion_autoevaluaciones
# Panel del evaluador: Aseguramiento también califica las evidencias que le tocan
import evaluador.evaluador as evaluador
from utils import ui

def menu(usuario):
    # Alertas de renovación al entrar
    registros.mostrar_alertas_renovacion(usuario)

    while True:
        print("""
===== MENÚ ASEGURAMIENTO DE LA CALIDAD =====
  1 - Agregar Registro Calificado (automático)
  2 - Consultar Registro Calificado
  3 - Autoevaluaciones (ver, notas, crear, cerrar, nombre, fechas)
  4 - Subir evidencias
  5 - Ver evidencias documentales
  6 - Asignar evidencia a un usuario
  7 - Gestionar asignaciones
  8 - Alertas de renovación
  9 - Calificar mis evidencias (panel del evaluador)
  10 - Salir
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            registros.agregar_registro_calificado(usuario)
        elif opcion == "2":
            registros.consultar_registro_calificado(usuario)
        elif opcion == "3":
            # "Ajustar fechas" ahora está dentro de este submenú
            gestion_autoevaluaciones.menu(usuario)
        elif opcion == "4":
            evidencias.subir_evidencias(usuario)
        elif opcion == "5":
            evidencias.ver_evidencias_documentales(usuario)
        elif opcion == "6":
            asignaciones.asignar_evidencia_a_usuario(usuario)
        elif opcion == "7":
            asignaciones.gestionar_asignaciones(usuario)
        elif opcion == "8":
            if registros.mostrar_alertas_renovacion(usuario) == 0:
                print("\nNo tienes alertas de renovación pendientes.")
            ui.pausa()
        elif opcion == "9":
            # Abre el mismo panel que ven los demás roles: sus evidencias asignadas
            evaluador.menu(usuario)
        elif opcion == "10":
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")