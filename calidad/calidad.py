# ============================================================================
# calidad/calidad.py  ->  MENÚ DE ASEGURAMIENTO DE LA CALIDAD
# Lo ven los roles de Calidad (ver ROLES_CALIDAD en usuarios/acciones.py).
# Desde aquí se gestiona todo el proceso:
#   registro calificado -> autoevaluación -> subir evidencias -> asignarlas
#   a evaluadores -> revisar/eliminar asignaciones.
#
# Casi todas las funciones siguen el mismo patrón de "cascada de selección":
#   Programa -> Registro calificado -> Autoevaluación -> Condición -> Evidencia
# Cada paso usa el resultado del anterior para filtrar la siguiente lista.
# ============================================================================
from dateutil.relativedelta import relativedelta
import datetime
import config.conexion as conexion
from utils import ui
from catalogos import listas

# Conexión propia de este archivo
connect = conexion.conectar()
database = connect[0]
cursor = connect[1]


def menu(usuario):
    # "usuario" es el diccionario del login; se necesita para saber QUIÉN asigna
    while True:
        print("""
===== MENÚ ASEGURAMIENTO DE LA CALIDAD =====
  1 - Agregar Registro Calificado
  2 - Consultar Registro Calificado
  3 - Crear autoevaluación y subir evidencias
  4 - Ver evidencias documentales
  5 - Asignar evidencia a un usuario
  6 - Gestionar asignaciones (Ver observaciones / Eliminar)
  7 - Salir
""")
        opcion = input("Elige una opción: ").strip()

        if opcion == "1":
            agregar_registro_calificado()
        elif opcion == "2":
            consultar_registro_calificado()
        elif opcion == "3":
            subir_evidencias()
        elif opcion == "4":
            ver_evidencias_documentales()
        elif opcion == "5":
            # Se le pasa el usuario actual para guardar quién hizo la asignación
            asignar_evidencia_a_usuario(usuario)
        elif opcion == "6":
            gestionar_asignaciones()  # <-- NUEVA OPCIÓN
        elif opcion == "7":
            print("Hasta pronto")
            break
        else:
            print("Opción no válida")



            """fechaInicio = input("Fecha de inicio (AAAA-MM-DD): ")

        # Calculamos la fecha de fin: inicio + 7 años
        fecha_en_formato_fecha = datetime.strptime(fechaInicio, "%Y-%m-%d")
        fecha_mas_siete = fecha_en_formato_fecha + relativedelta(years=7)
        fechaFin = fecha_mas_siete.strftime("%Y-%m-%d")

        print(f"La fecha de fin es: {fechaFin}")"""


def agregar_registro_calificado():
    # Crea un registro calificado para un programa.
    # Elegir el programa de la lista (devuelve su id)
    programas = listas.listar_programas()
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    codigo = ui.pedir_texto("Código del registro (ej: RC-2026-001)")
    #nombre = ui.pedir_texto("Nombre del registro")
    # La fecha de inicio es opcional: si se deja vacía se usa el momento actual
    fecha_inicio = input("Fecha inicio YYYY-MM-DD [hoy]: ").strip()
    fecha_fin = ui.pedir_texto("Fecha fin YYYY-MM-DD")

    # La columna es DATETIME (fecha + hora), por eso se completa la hora:
    # inicio -> 00:00:00 (comienzo del día) y fin -> 23:59:59 (final del día)
    if not fecha_inicio:
        fecha_inicio = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    else:
        fecha_inicio = fecha_inicio + " 00:00:00"
    fecha_fin = fecha_fin + " 23:59:59"
    # NOTA: no se valida el formato de las fechas; si se escribe mal, MySQL
    # rechaza el INSERT y se muestra el error en el except de abajo.

    sql = """INSERT INTO registro_calificado
             (codigo_registro,fecha_inicio, fecha_fin, id_programaFK)
             VALUES (%s, %s, %s, %s)
             """
    try:
        ui.barra_carga("Guardando registro")
        cursor.execute(sql, (codigo, fecha_inicio, fecha_fin, id_programa))
        database.commit()
        print("Registro calificado agregado correctamente")
    except Exception as e:
        # Por ejemplo: código de registro repetido (la columna es UNIQUE)
        print("Error al guardar:", e)


def consultar_registro_calificado():
    # Muestra los registros calificados de un programa
    programas = listas.listar_programas()
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, nombre_registro,
                  fecha_inicio, fecha_fin
           FROM registro_calificado
           WHERE id_programaFK = %s""",
        (id_programa,)
    )
    registros = cursor.fetchall()

    if not registros:
        print("Ese programa no tiene registro calificado")
        return

    # Se muestra el ID del programa (no su nombre) en el título
    print(f"\nRegistros del programa {id_programa}:")
    for r in registros:
        # r[0]=id  r[1]=código  r[2]=nombre  r[3]=fecha inicio  r[4]=fecha fin
        print(f"  ID: {r[0]} | {r[1]} - {r[2]}")
        print(f"      {r[3]} → {r[4]}")
        print("  -------------------------")
    ui.pausa()


def subir_evidencias():
    # Flujo: elegir programa -> registro -> autoevaluación (o crearla) ->
    # condición -> evidencia -> "subir" el documento.

    # --- 1. Programa ---
    programas = listas.listar_programas()
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    # --- 2. Registro ---
    # Solo los registros calificados de ESE programa
    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, nombre_registro
           FROM registro_calificado WHERE id_programaFK = %s""",
        (id_programa,)
    )
    regs = cursor.fetchall()
    if not regs:
        print("Ese programa no tiene registro calificado.")
        return
    opciones_reg = [(r[0], f"{r[1]} - {r[2]}") for r in regs]
    id_registro = ui.elegir_opcion("Registros calificados", opciones_reg)
    if id_registro is None:
        return

    # --- 3. Autoevaluación ---
    # Autoevaluaciones que ya existen para ese registro
    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion, fecha_autoevaluacion
           FROM autoevaluacion WHERE id_registro_calificadoFK = %s""",
        (id_registro,)
    )
    autos = cursor.fetchall()

    id_auto = None
    if autos:
        # Hay autoevaluaciones: se listan y se agrega al final la opción de crear una nueva.
        # El id -1 es un valor "inventado" que no existe en la BD y sirve de bandera.
        opts = [(a[0], f"{a[1]} ({a[2]})") for a in autos]
        opts.append((-1, "Crear una nueva autoevaluación"))
        elegido = ui.elegir_opcion("Autoevaluaciones", opts)
        if elegido == -1:
            id_auto = _crear_autoevaluacion(id_registro)
        else:
            id_auto = elegido
    else:
        # No hay ninguna: se crea de una vez
        print("\nNo hay autoevaluaciones. Se creará una nueva.")
        id_auto = _crear_autoevaluacion(id_registro)

    # Si no se pudo elegir ni crear (id None), se cancela todo
    if not id_auto:
        return

    # --- 4. Condición ---
    condiciones = listas.listar_condiciones()
    id_condicion = ui.elegir_opcion("Condiciones", condiciones)
    if id_condicion is None:
        return

    # --- 5. Elegir Evidencia ---
    # Solo las evidencias que pertenecen a la condición elegida
    cursor.execute(
        """SELECT id_evidencia, codigo_evidencia, nombre_evidencia
           FROM evidencia WHERE id_condicionFK = %s""",
        (id_condicion,)
    )
    evidencias = cursor.fetchall()
    if not evidencias:
        print("Esa condición no tiene evidencias")
        return
    opciones_evid = [(e[0], f"[{e[1]}] {e[2]}") for e in evidencias]
    id_evid = ui.elegir_opcion("¿A qué evidencia le vas a subir el documento?", opciones_evid)
    if id_evid is None:
        return

    # --- 6. Subir archivo ---
    # IMPORTANTE: aquí NO se copia ningún archivo real; solo se guarda el
    # NOMBRE y una ruta de texto en la base de datos.
    archivo = ui.pedir_texto("Nombre del archivo (ej: informe.pdf)")
    ruta = "documentos/" + archivo
    # tipo = lo que está después del último punto (pdf, docx...). Sin punto -> "desconocido"
    tipo = archivo.split(".")[-1] if "." in archivo else "desconocido"
    fecha = datetime.date.today()

    try:
        ui.barra_carga("Subiendo documento", duracion=1.0)
        # Insertar documento
        cursor.execute(
            """INSERT INTO evidencia_documental
               (nombre_documental, tipo_archivo, ruta_archivo, fecha_documental,
                id_evidenciaFK, id_autoevaluacionFK)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (archivo, tipo, ruta, fecha, id_evid, id_auto)
        )
        # Actualizar estado de la asignación
        # Si esa evidencia ya estaba asignada a alguien ('pendiente'), pasa a
        # 'cargada' para avisarle al evaluador que ya hay documento para revisar.
        cursor.execute(
            """UPDATE asignacion_evidencia 
               SET estado = 'cargada' 
               WHERE id_evidenciaFK = %s AND id_autoevaluacionFK = %s AND estado = 'pendiente'""",
            (id_evid, id_auto)
        )
        # Un solo commit para las dos operaciones: ambas se guardan juntas
        database.commit()
        print("✅ Documento subido correctamente.")
    except Exception as err:
        print("❌ Error al subir:", err)


def _crear_autoevaluacion(id_registro):
    # El guion bajo al inicio indica que es una función "interna" de este archivo
    # (la usan subir_evidencias, no el menú). Devuelve el id nuevo o None si falló.
    nombre = input("Nombre de la autoevaluación [Autoevaluación hoy]: ").strip()
    # Si no escribe nada, se usa un nombre automático con la fecha de hoy
    if not nombre:
        nombre = f"Autoevaluación {datetime.date.today()}"
    fecha = datetime.date.today()
    try:
        cursor.execute(
            """INSERT INTO autoevaluacion
               (nombre_autoevaluacion, id_registro_calificadoFK, fecha_autoevaluacion)
               VALUES (%s, %s, %s)""",
            (nombre, id_registro, fecha)
        )
        database.commit()
        # lastrowid = el id (AUTO_INCREMENT) de la fila que se acaba de insertar
        print(f"Autoevaluación creada (ID {cursor.lastrowid})")
        return cursor.lastrowid
    except Exception as e:
        print("Error al crear autoevaluación:", e)
        return None


def ver_evidencias_documentales():
    # Muestra los últimos 30 documentos subidos (más recientes primero).
    # Une evidencia_documental con evidencia y autoevaluacion para mostrar nombres, no solo ids.
    cursor.execute(
        """SELECT ed.id_evidencia_documental, ed.nombre_documental, ed.tipo_archivo,
                  ed.fecha_documental, e.nombre_evidencia, a.nombre_autoevaluacion
           FROM evidencia_documental ed
           INNER JOIN evidencia e ON ed.id_evidenciaFK = e.id_evidencia
           INNER JOIN autoevaluacion a ON ed.id_autoevaluacionFK = a.id_autoevaluacion
           ORDER BY ed.fecha_documental DESC
           LIMIT 30"""
    )
    docs = cursor.fetchall()
    if not docs:
        print("\nNo hay evidencias documentales cargadas")
        return

    print("\n===== EVIDENCIAS DOCUMENTALES (últimas 30) =====")
    for d in docs:
        # d[0]=id  d[1]=nombre archivo  d[2]=tipo  d[3]=fecha  d[4]=evidencia  d[5]=autoevaluación
        print(f"  [{d[0]}] {d[1]} ({d[2]}) - {d[3]}")
        print(f"       Evidencia: {d[4]}")
        print(f"       Autoevaluación: {d[5]}")
        print("  -------------------------")
    ui.pausa()

def asignar_evidencia_a_usuario(usuario_actual):
    # Calidad le asigna una evidencia a un usuario para que la evalúe.
    # "usuario_actual" es quien está asignando (se guarda para saber quién fue).

    # --- 1. Programa ---
    programas = listas.listar_programas()
    id_programa = ui.elegir_opcion("Programas disponibles", programas)
    if id_programa is None:
        return

    # --- 2. Registro Calificado ---
    cursor.execute(
        """SELECT id_registro_calificado, codigo_registro, nombre_registro
           FROM registro_calificado WHERE id_programaFK = %s""",
        (id_programa,)
    )
    regs = cursor.fetchall()
    if not regs:
        print("Ese programa no tiene registro calificado.")
        return
    opciones_reg = [(r[0], f"{r[1]} - {r[2]}") for r in regs]
    id_registro = ui.elegir_opcion("Registros calificados", opciones_reg)
    if id_registro is None:
        return

    # --- 3. Autoevaluación ---
    # Aquí solo se pueden elegir autoevaluaciones existentes (no se crean)
    cursor.execute(
        """SELECT id_autoevaluacion, nombre_autoevaluacion
           FROM autoevaluacion WHERE id_registro_calificadoFK = %s""",
        (id_registro,)
    )
    autos = cursor.fetchall()
    if not autos:
        print("No hay autoevaluaciones. Crea una primero (Opción 3).")
        return
    opts = [(a[0], a[1]) for a in autos]
    id_auto = ui.elegir_opcion("Autoevaluaciones", opts)
    if id_auto is None:
        return

    # --- 4. Condición ---
    condiciones = listas.listar_condiciones()
    id_condicion = ui.elegir_opcion("Condiciones", condiciones)
    if id_condicion is None:
        return

    # --- 5. Evidencia ---
    cursor.execute(
        """SELECT id_evidencia, codigo_evidencia, nombre_evidencia
           FROM evidencia WHERE id_condicionFK = %s""",
        (id_condicion,)
    )
    evidencias = cursor.fetchall()
    if not evidencias:
        print("Esa condición no tiene evidencias")
        return
    opciones_evid = [(e[0], f"[{e[1]}] {e[2]}") for e in evidencias]
    id_evid = ui.elegir_opcion("¿Qué evidencia vas a asignar?", opciones_evid)
    if id_evid is None:
        return

    # --- 6. Usuario a asignar ---
    # Se listan TODOS los usuarios con su rol (sin filtrar por centro ni por si
    # el rol es adecuado para esa evidencia).
    print("\nCargando usuarios...")
    cursor.execute("""SELECT u.id_usuario, u.nombres_usuario, r.nombre_rol 
                      FROM usuario u 
                      INNER JOIN rol r ON u.id_rolFK = r.id_rol""") 
    usuarios = cursor.fetchall()
    
    if not usuarios:
        print("No hay usuarios registrados.")
        return
        
    opciones_user = [(u[0], f"{u[1]} - Rol: {u[2]}") for u in usuarios]
    id_user = ui.elegir_opcion("¿A qué usuario se la vas a asignar?", opciones_user)
    if id_user is None:
        return

    # --- 7. Guardar en BD ---
    # Se crea la asignación en estado 'pendiente'.
    #   id_usuarioFK        = quien evaluará
    #   id_usuario_asignaFK = quien asigna (el usuario de Calidad que tiene la sesión abierta)
    sql = """INSERT INTO asignacion_evidencia
             (id_autoevaluacionFK, id_evidenciaFK, id_usuarioFK, id_usuario_asignaFK, estado)
             VALUES (%s, %s, %s, %s, 'pendiente')"""
    try:
        ui.barra_carga("Asignando evidencia")
        cursor.execute(sql, (id_auto, id_evid, id_user, usuario_actual["id"]))
        database.commit()
        print("✅ Evidencia asignada correctamente al usuario.")
    except Exception as e:
        print("❌ Error al asignar:", e)


def gestionar_asignaciones():
    # Panel para que Calidad vea todas las asignaciones, lo que opinaron los
    # evaluadores, y pueda borrar una asignación hecha por error.
    print("\n===== GESTIONAR ASIGNACIONES =====")
    
    # 1. Mostrar todas las asignaciones con su estado y observaciones
    # (las más recientes primero, por id descendente)
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, 
               u.nombres_usuario, a.estado, a.observacion_evaluador
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN usuario u ON a.id_usuarioFK = u.id_usuario
        ORDER BY a.id_asignacion DESC
    """)
    asignaciones = cursor.fetchall()

    if not asignaciones:
        print("No hay asignaciones registradas en el sistema.")
        return

    print("\n--- HISTORIAL DE ASIGNACIONES ---")
    for a in asignaciones:
        # a[0]=id, a[1]=codigo, a[2]=evidencia, a[3]=usuario, a[4]=estado, a[5]=observacion
        print(f"ID Asignación: {a[0]} | Evidencia: [{a[1]}] {a[2]}")
        print(f"  Asignada a: {a[3]}")
        print(f"  Estado: {a[4].upper()}")
        if a[5]:
            print(f"  💬 Observación del Evaluador: {a[5]}")
        print("  --------------------------------------------------")

    # 2. Preguntar si quiere eliminar alguna
    print("\nSi deseas eliminar una asignación (por error), escribe su ID.")
    print("Si no deseas eliminar nada, presiona Enter.")
    id_borrar = input("ID a eliminar (o Enter para salir): ").strip()

    # isdigit() es False si quedó vacío o tiene letras -> entonces no borra nada
    if id_borrar.isdigit():
        try:
            # Borramos la asignación
            # (se borra directo, sin pedir confirmación; si ya estaba calificada, se pierde la calificación)
            cursor.execute("DELETE FROM asignacion_evidencia WHERE id_asignacion = %s", (id_borrar,))
            database.commit()
            print(f"✅ Asignación #{id_borrar} eliminada correctamente.")
        except Exception as e:
            print(f"❌ Error al eliminar: {e}")
    else:
        print("Volviendo al menú...")
