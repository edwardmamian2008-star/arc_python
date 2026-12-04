# ============================================================================
# calidad/selectores.py  ->  LISTAS DE ELECCIÓN COMPARTIDAS
# La cascada Programa -> Registro -> Autoevaluación -> Condición -> Evidencia
# estaba repetida en varias funciones; aquí queda escrita una sola vez.
# ============================================================================
import config.conexion as conexion
from utils import ui
from catalogos import listas
import calidad.autoevaluaciones as autoevaluaciones

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def elegir_registro(id_programa):
    # Lista los registros calificados de un programa (solo con su código y sus
    # fechas, porque la tabla ya no tiene nombre_registro) y devuelve el id
    # del que se elija. Devuelve None si no hay registros o se cancela.
    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, fecha_inicio, fecha_fin
           FROM registro_calificado WHERE id_programaFK = %s""",
        (id_programa,)
    )
    regs = cursor.fetchall()
    if not regs:
        print("Ese programa no tiene registro calificado.")
        return None
    opciones_reg = [(r[0], f"{r[1]} ({r[2]:%Y-%m-%d} → {r[3]:%Y-%m-%d})") for r in regs]
    return ui.elegir_opcion("Registros calificados", opciones_reg)


def elegir_autoevaluacion(id_registro):
    # Lista las autoevaluaciones del registro y devuelve el id de la elegida
    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion, fecha_programada,
                  estado_autoevaluacion
           FROM autoevaluacion
           WHERE id_registro_calificadoFK = %s
           ORDER BY numero_autoevaluacion""",
        (id_registro,)
    )
    autos = cursor.fetchall()
    if not autos:
        print("Ese registro no tiene autoevaluaciones.")
        return None
    opts = [(a[0], f"{a[1]} (programada {a[2]}) [{a[3]}]") for a in autos]
    return ui.elegir_opcion("Autoevaluaciones", opts)


def elegir_hasta_autoevaluacion(id_centro=None):
    # Programa -> Registro -> Autoevaluación. Devuelve (id_registro, id_autoevaluacion)
    # o (None, None) si se cancela. Si se pasa id_centro, solo deja elegir programas
    # de ESE centro.
    # Con id_centro, la lista ya trae SOLO los programas de ese centro
    programas = listas.listar_programas(id_centro=id_centro)
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return None, None

    if id_centro is not None:
        # Validamos que el programa pertenezca al centro del usuario
        cursor.execute(
            "SELECT id_centro_formacionFK FROM programa WHERE id_programa = %s",
            (id_programa,)
        )
        fila = cursor.fetchone()
        
        # Si el programa tiene un centro asignado y NO coincide con el del usuario, bloqueamos.
        if fila and fila[0] is not None and fila[0] != id_centro:
            print(f"\n❌ ERROR: El programa seleccionado pertenece al centro {fila[0]}, pero tú eres del centro {id_centro}.")
            print("Solo puedes gestionar programas de tu propio centro.")
            return None, None

    id_registro = elegir_registro(id_programa)
    if id_registro is None:
        return None, None

    # Si es un registro viejo al que le falta alguna autoevaluación, se completa
    autoevaluaciones.asegurar_autoevaluaciones(id_registro)
    id_auto = elegir_autoevaluacion(id_registro)
    if not id_auto:
        return None, None
    return id_registro, id_auto


def elegir_evidencia(pregunta):
    # Condición -> Evidencia. Devuelve el id de la evidencia o None.
    condiciones = listas.listar_condiciones()
    id_condicion = ui.elegir_opcion("Condiciones", condiciones)
    if id_condicion is None:
        return None

    # Solo las evidencias que pertenecen a la condición elegida
    cursor.execute(
        """SELECT id_evidencia, codigo_evidencia, nombre_evidencia
           FROM evidencia WHERE id_condicionFK = %s""",
        (id_condicion,)
    )
    evidencias = cursor.fetchall()
    if not evidencias:
        print("Esa condición no tiene evidencias")
        return None
    opciones_evid = [(e[0], f"[{e[1]}] {e[2]}") for e in evidencias]
    return ui.elegir_opcion(pregunta, opciones_evid)