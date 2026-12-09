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
# Trámite de renovación de RC (paquete simulado + crear registro nuevo ligado)
# Las ALERTAS (opción 7) no se tocan: solo avisan. El trámite es la opción 8.
import renovacion_rc.acciones as renovacion_acciones
from utils import ui


def menu(usuario):
    # Alertas de renovación al entrar (solo aviso; no se modificó esta lógica)
    registros.mostrar_alertas_renovacion(usuario)

    while True:
        print("""
===== MENÚ ASEGURAMIENTO DE LA CALIDAD =====
  1 - Agregar Registro Calificado (automático)
  2 - Consultar Registro Calificado
  3 - Autoevaluaciones (ver, notas, crear, cerrar, nombre, fechas)
  4 - Subir evidencias
  5 - Ver evidencias documentales
  6 - Evaluadores (reparto, excepciones, historial)
  7 - Alertas de renovación
  8 - Renovación de Registro Calificado
  9 - Calificar mis evidencias (panel del evaluador)
  10 - Salir
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            registros.agregar_registro_calificado(usuario)
        elif opcion == "2":
            registros.consultar_registro_calificado(usuario)
        elif opcion == "3":
            gestion_autoevaluaciones.menu(usuario)
        elif opcion == "4":
            evidencias.subir_evidencias(usuario)
        elif opcion == "5":
            evidencias.ver_evidencias_documentales(usuario)
        elif opcion == "6":
            # Unifica la antigua "Asignar" + "Gestionar asignaciones"
            asignaciones.gestionar_asignaciones(usuario)
        elif opcion == "7":
            # SOLO AVISA. No se cambió el comportamiento de las alertas.
            if registros.mostrar_alertas_renovacion(usuario) == 0:
                print("\nNo tienes alertas de renovación pendientes.")
            ui.pausa()
        elif opcion == "8":
            # Trámite de renovación (checklist simulado + RC nuevo)
            # Vive en renovacion_rc/ (modelo + acciones), no dentro de registros.py
            renovacion_acciones.Acciones().menu(usuario)
        elif opcion == "9":
            evaluador.menu(usuario)
        elif opcion == "10":
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")