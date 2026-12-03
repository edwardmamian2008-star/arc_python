import config.conexion as conexion
from utils import ui

connect = conexion.conectar()
database = connect[0]
cursor = connect[1]

def menu(usuario):
    id_usuario = usuario["id"]
    nombre = usuario["nombres"] 
    
    while True:
        print(f"\n===== PANEL EVALUADOR: {nombre} =====")
        print("1 - Ver mis evidencias asignadas")
        print("2 - Calificar una evidencia")
        print("3 - Salir")
        
        opcion = input("Elige una opción: ").strip()
        
        if opcion == "1":
            ver_mis_evidencias(id_usuario)
        elif opcion == "2":
            calificar_evidencia(id_usuario)
        elif opcion == "3":
            break
        else:
            print("Opción no válida")

def ver_mis_evidencias(id_usuario):
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, a.estado,
               c.nombre_condicion, a.observaciones
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        INNER JOIN condicion c ON e.id_condicionFK = c.id_condicion
        WHERE a.id_usuarioFK = %s
        ORDER BY a.estado DESC, c.numero_condicion
    """, (id_usuario,))
    
    asignaciones = cursor.fetchall()
    
    if not asignaciones:
        print("\n❌ No tienes evidencias asignadas pendientes por revisar.")
        ui.pausa()
        return
        
    print("\n--- MIS EVIDENCIAS ASIGNADAS ---")
    for a in asignaciones:
        estado_icono = "🟢" if a[3] == "cargada" else "🔴" if a[3] == "pendiente" else "✅"
        print(f"  {estado_icono} [{a[1]}] {a[2]}")
        print(f"     Condición: {a[4]} | Estado: {a[3].upper()}")
        if a[5]:
            print(f"     Observación: {a[5]}")
    ui.pausa()

def calificar_evidencia(id_usuario):
    cursor.execute("""
        SELECT a.id_asignacion, e.codigo_evidencia, e.nombre_evidencia, a.id_evidenciaFK
        FROM asignacion_evidencia a
        INNER JOIN evidencia e ON a.id_evidenciaFK = e.id_evidencia
        WHERE a.id_usuarioFK = %s AND a.estado != 'revisada'
    """, (id_usuario,))
    
    pendientes = cursor.fetchall()
    if not pendientes:
        print("\nNo tienes evidencias pendientes por calificar.")
        return
        
    opciones = [(p[0], f"[{p[1]}] {p[2]}") for p in pendientes]
    id_asignacion = ui.elegir_opcion("¿Qué evidencia vas a calificar?", opciones)
    if id_asignacion is None:
        return
        
    id_evidencia = None
    for p in pendientes:
        if p[0] == id_asignacion:
            id_evidencia = p[3]
            break
            
    cursor.execute("SELECT id_condicionFK FROM evidencia WHERE id_evidencia = %s", (id_evidencia,))
    res = cursor.fetchone()
    if not res:
        print("Error: No se encontró la condición de esta evidencia.")
        return
    id_condicion = res[0]

    cursor.execute("""
        SELECT id_escala_valoracion, grado_cumplimiento, porcentaje 
        FROM escala_valoracion WHERE id_condicionFK = %s
    """, (id_condicion,))
    
    escalas = cursor.fetchall()
    if not escalas:
        print("Error: No hay escala de valoración configurada para esta condición.")
        return
        
    opciones_escala = [(e[0], f"{e[1]} ({e[2]}%)") for e in escalas]
    id_escala = ui.elegir_opcion("Califique esta evidencia", opciones_escala)
    if id_escala is None:
        return
        
    obs = input("Observación del evaluador (opcional): ").strip()
    
    sql = """
        UPDATE asignacion_evidencia 
        SET estado = 'revisada', 
            id_escala_valoracionFK = %s, 
            observacion_evaluador = %s,
            fecha_calificacion = NOW()
        WHERE id_asignacion = %s
    """
    try:
        ui.barra_carga("Calificando")
        cursor.execute(sql, (id_escala, obs, id_asignacion))
        database.commit()
        print("✅ Evidencia calificada y guardada.")
    except Exception as e:
        print("❌ Error al calificar:", e)