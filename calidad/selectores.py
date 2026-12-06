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
    # Lista los registros calificados de un programa, con su vigencia y su ESTADO de
    # hoy (vigente / por_renovar / vencido / renovado), y devuelve el id del que se
    # elija. Devuelve None si no hay registros o se cancela.
    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, fecha_inicio, fecha_fin, estado_registro
           FROM v_registro_estado WHERE id_programaFK = %s ORDER BY fecha_inicio""",
        (id_programa,)
    )
    regs = cursor.fetchall()
    if not regs:
        print("Ese programa no tiene registro calificado.")
        return None
    opciones_reg = [
        (r[0], f"{r[1]} ({r[2]:%Y-%m-%d} → {r[3]:%Y-%m-%d}) [{r[4].upper()}]") for r in regs
    ]
    return ui.elegir_opcion("Registros calificados", opciones_reg)


def elegir_autoevaluacion(id_registro):
    # Lista las autoevaluaciones del registro y devuelve el id de la elegida.
    # Se muestran como "Autoevaluación 1: nombre" usando autoevaluaciones.etiqueta().
    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion, fecha_programada,
                  estado_autoevaluacion, numero_autoevaluacion
           FROM autoevaluacion
           WHERE id_registro_calificadoFK = %s
           ORDER BY numero_autoevaluacion""",
        (id_registro,)
    )
    autos = cursor.fetchall()
    if not autos:
        # Las autoevaluaciones ya no nacen con el registro: hay que crearlas
        print("Ese registro todavía no tiene autoevaluaciones creadas.")
        print("   Créala en: Autoevaluaciones → Crear autoevaluación.")
        return None
    # a[0]=id a[1]=nombre a[2]=programada a[3]=estado a[4]=número
    opts = [(a[0], f"{autoevaluaciones.etiqueta(a[4], a[1])} (programada {a[2]}) [{a[3]}]") for a in autos]
    return ui.elegir_opcion("Autoevaluaciones", opts)


def elegir_hasta_registro(id_centro=None):
    # Programa -> Registro. Devuelve el id del registro o None si se cancela.
    # Si se pasa id_centro, solo deja elegir programas de ESE centro.
    # Con id_centro, la lista ya trae SOLO los programas de ese centro
    programas = listas.listar_programas(id_centro=id_centro)
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return None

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
            return None

    return elegir_registro(id_programa)


def elegir_hasta_autoevaluacion(id_centro=None, requiere_en_curso=False):
    # Programa -> Registro -> Autoevaluación. Devuelve (id_registro, id_autoevaluacion)
    # o (None, None) si se cancela. Si se pasa id_centro, solo deja elegir programas
    # de ESE centro.
    # requiere_en_curso=True -> solo deja continuar si la autoevaluación elegida está
    # ABIERTA (en_curso). Lo usan subir y asignar evidencias.
    id_registro = elegir_hasta_registro(id_centro)
    if id_registro is None:
        return None, None

    id_auto = elegir_autoevaluacion(id_registro)
    if not id_auto:
        return None, None

    # Para subir o asignar evidencias, la autoevaluación debe estar ABIERTA (en_curso)
    if requiere_en_curso:
        cursor.execute(
            """SELECT nombre_autoevaluacion, numero_autoevaluacion, estado_autoevaluacion
               FROM autoevaluacion WHERE id_autoevaluacion = %s""",
            (id_auto,)
        )
        nombre, numero, estado = cursor.fetchone()
        etiq = autoevaluaciones.etiqueta(numero, nombre)
        if estado == "programada":
            print(f"\n❌ '{etiq}' no está abierta (quedó 'programada' de una versión anterior).")
            return None, None
        if estado == "cerrada":
            print(f"\n❌ '{etiq}' ya está cerrada; no admite más cambios.")
            return None, None
    return id_registro, id_auto


def elegir_evidencia(pregunta, id_auto=None):
    # Condición -> Evidencia. Devuelve el id de la evidencia o None.
    # Si se pasa id_auto (la autoevaluación con la que se está trabajando), se muestran
    # CHULITOS de avance de documentos:
    #   ✅ = ya tiene documento (condición completa si todas sus evidencias lo tienen)
    #   ⬜ = falta documento
    # y arriba una barra "Condiciones completas: 3/9" que dice COMPLETO al llegar a 9/9.
    if id_auto is None:
        condiciones = listas.listar_condiciones()
    else:
        avance = autoevaluaciones.avance_condiciones(id_auto)
        completas = sum(1 for c in avance if c[3] > 0 and c[4] >= c[3])
        print("\nAvance de documentos por condición:")
        ui.mostrar_progreso("Condiciones completas", completas, len(avance))
        # c[0]=id c[1]=número c[2]=nombre c[3]=total evidencias c[4]=con documento
        condiciones = [
            (c[0], f"{'✅' if c[3] > 0 and c[4] >= c[3] else '⬜'} ({c[1]}) {c[2]}  — {c[4]}/{c[3]} evidencias")
            for c in avance
        ]
    id_condicion = ui.elegir_opcion("Condiciones", condiciones)
    if id_condicion is None:
        return None

    # Solo las evidencias que pertenecen a la condición elegida.
    # El 4º dato (tiene_doc) vale 1 si la evidencia ya tiene documento en esta autoevaluación.
    if id_auto is None:
        cursor.execute(
            """SELECT id_evidencia, codigo_evidencia, nombre_evidencia, 0
               FROM evidencia WHERE id_condicionFK = %s ORDER BY orden_evidencia""",
            (id_condicion,)
        )
    else:
        cursor.execute(
            """SELECT e.id_evidencia, e.codigo_evidencia, e.nombre_evidencia,
                      EXISTS (SELECT 1 FROM evidencia_documental d
                              WHERE d.id_evidenciaFK = e.id_evidencia
                                AND d.id_autoevaluacionFK = %s)
               FROM evidencia e WHERE e.id_condicionFK = %s ORDER BY e.orden_evidencia""",
            (id_auto, id_condicion)
        )
    evidencias = cursor.fetchall()
    if not evidencias:
        print("Esa condición no tiene evidencias")
        return None
    if id_auto is None:
        opciones_evid = [(e[0], f"[{e[1]}] {e[2]}") for e in evidencias]
    else:
        opciones_evid = [(e[0], f"{'✅' if e[3] else '⬜'} [{e[1]}] {e[2]}") for e in evidencias]
    return ui.elegir_opcion(pregunta, opciones_evid)