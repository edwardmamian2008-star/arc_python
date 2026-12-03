# proyecto_arc
Autoevaluación de Registro Calificado - SENA

Consola Python + MySQL (base `proyecto_arc`).

## Setup
1. Importar la base:
   mysql -u root -p < mass.sql
2. Migración tipo de documento:
   mysql -u root -p proyecto_arc < migracion_tipo_documento.sql
3. Instalar dependencia:
   pip install -r requirements.txt
4. Ajustar usuario/clave en config/conexion.py si hace falta
5. Ejecutar:
   python main.py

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
 ## falta subir la docuemntacion con ia 