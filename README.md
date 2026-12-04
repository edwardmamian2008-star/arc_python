# proyecto_arc
Autoevaluación de Registro Calificado - SENA

Consola Python + MySQL (base `proyecto_arc`).


## Funciones
- Registro con tipo de documento, filtro Regional → Centro, rol
- Login con barra de carga y 3 intentos
- Menú Calidad (registro calificado, autoevaluación, evidencias)
- Menú Evaluador / revisión


para que pueda colocar la nota 
def menu(usuario):
    id_usuario = usuario["id"]
    nombre = usuario["nombres"] 
    
    while True:
        print(f"\n===== PANEL EVALUADOR: {nombre} =====")
        print("1 - Ver mis evidencias asignadas")
        print("2 - Calificar una evidencia (con escala)")
        print("3 - Calificar con nota manual (MODO PRUEBA)") # <-- NUEVA
        print("4 - Salir") # <-- Cambia el 3 por el 4
        # ... (el resto del menú igual)
        
        opcion = input("Elige una opción: ").strip()
        
        if opcion == "1":
            ver_mis_evidencias(id_usuario)
        elif opcion == "2":
            calificar_evidencia(id_usuario)
        elif opcion == "3": # <-- NUEVA
            calificar_manual(id_usuario)
        elif opcion == "4":
            break
        else:
            print("Opción no válida")
             -menu(usuario) en evaluador.py se agrega .,


#getpass.getpass    para ocultar la clave while is 
## esta documentado el codigo  


## queda pendiente lo de paln de mejoramiento , solucionarlo el jueves

## queda pendiente configurar todos los apartados de aseguramiento general ., 
calidad general va poder ver todos los registros calificados , de las regionales...

Aseguramiento de la Calidad (por centro): crea y consulta registros calificados, sube evidencias, las asigna a evaluadores, gestiona las asignaciones y recibe alertas de renovación.
Aseguramiento de la Calidad – Dirección General: menú nacional aparte (en construcción, ver Próximos pasos).
Evaluador: ve las evidencias que le asignaron y las califica con la escala de valoración.

sql actualizado, haz un commit aparte para cada uno, así el historial queda claro
