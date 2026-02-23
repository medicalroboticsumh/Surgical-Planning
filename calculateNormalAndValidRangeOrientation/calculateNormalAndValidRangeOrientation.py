'''
Este modulo muestra una interfaz en 3D Slicer que permite seleccionar los fiduciales (puntos) con los que se va a trabajar, 
ademas de indicar manualmente el angulo maximo (en grados) que se considera valido para la trayectoria de entrada del efector final.

El modulo tiene en cuenta las posibles transformaciones aplicadas tanto a los modelos o fiduciales como al sistema de referencia de 
la escena, con el fin de realizar un calculo correcto de las normales y una representacion adecuada de los conos resultantes (definidos por 
la amplitud maxima del angulo establecido por el experto en la interfaz).

El resultado de este modulo es un archivo .csv con los datos separados por comas (delimitador que facilita su posterior carga en Matlab), 
con el siguiente formato: F_num, X, Y, Z, roll (giro sobre Z), pitch (giro sobre Y), yaw (giro sobre X), anguloValido (grados), 0/1 
El ultimo valor corresponde a un booleano que indica si la trayectoria se considera inactiva (0) o activa (1) para la herramienta ubicada en el 
efector final del robot.
'''

'''
En VTK, la función que extrae “Euler angles” utiliza la misma convención que los ángulos roll-pitch-yaw usados en robótica: son rotaciones intrínsecas (móviles) aplicadas sobre 
los ejes del propio objeto. Por tanto, aunque VTK los llame Euler, en realidad corresponden exactamente a RPY reales y son totalmente compatibles con robots, MATLAB y 3D Slicer.
 No estás obteniendo ángulos respecto a ejes globales ni un sistema fijo, sino las rotaciones móviles correctas.
'''

### 1 BLOQUE INICIAL DEL MODULO 
import os
import csv
import numpy as np
import slicer
import vtk
import re
from slicer.ScriptedLoadableModule import *
import qt
import unittest

# Parámetros
#MODEL_NAME = "ModeloCraneoNormales"
#MODEL_NAME = "liver"
#MODEL_NAME = "CilindroCalidad"
#MODEL_NAME = "Cilindro_nuevo"
#MODEL_NAME = "Blender_remesh"
#MODEL_NAME = "Sonda_quadmesh"
MODEL_NAME = "craneo"
#MODEL_NAME = "prueba1"
FIDUCIAL_PREFIX = "F_"
LINE_LENGTH = 30
ALTURA_UMBRAL = 6  # Umbral para agrupar puntos cercanos

### 2. DEFINICION DEL MODULO 
class calculateNormalAndValidRangeOrientation(ScriptedLoadableModule):
    """Define información del módulo"""
    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "calculate Normal And Valid Range Orientation"
        self.parent.categories = ["SurgicalPlanning"]
        self.parent.contributors = ["Marina Poveda-Perez"]
        self.parent.helpText =  "Este módulo permite seleccionar puntos fiduciales en un modelo 3D y calcular su orientación normal. " \
        "Genera un cono visual que representa el rango de entrada permitido, definido por un ángulo máximo establecido por el cirujano. "
        "Tiene en cuenta las transformaciones aplicadas en la escena para un cálculo preciso. "
        "El resultado puede exportarse a un archivo CSV con coordenadas, ángulos de orientación (Roll, Pitch, Yaw) y un indicador de validez de trayectoria."
        self.parent.acknowledgementText = "Basado en calculateNormalAndValidRangeOrientation.py"

        # Especificar el icono
        iconPath = os.path.join(os.path.dirname(__file__), 'Resources/Icons', 'calculateNormalAndValidRangeOrientation.png')
        if os.path.exists(iconPath):  # Verificar que el archivo existe
            self.parent.icon = qt.QIcon(iconPath)
        else:
            print(f"Advertencia: El ícono no se encontró en {iconPath}")

### 3. INTERFAZ GRAFICA (WIDGET)
class calculateNormalAndValidRangeOrientationWidget(ScriptedLoadableModuleWidget):
    """Define la interfaz gráfica del módulo"""
    def setup(self): #aqui se definen los botones
        ScriptedLoadableModuleWidget.setup(self)

       # Crear el selector de fiduciales manualmente usando QListWidget
        """
        QListWidget es un widget de la biblioteca Qt que permite mostrar una lista de elementos, 
        cada uno de los cuales puede ser seleccionado de forma individual o múltiple.
        """
        self.fiducialListWidget = qt.QListWidget()
        self.fiducialListWidget.setSelectionMode(qt.QAbstractItemView.MultiSelection) ##especificamos que la seleccion es multiple 
        self.layout.addWidget(self.fiducialListWidget)

        # Botón para actualizar la lista de fiduciales
        self.refreshButton = qt.QPushButton("Actualizar Lista de Fiduciales")
        self.refreshButton.connect('clicked(bool)', self.populateFiducialList) #funcion para seleccionar los puntos de manera manual
        self.layout.addWidget(self.refreshButton)

        # Botón para seleccionar todos los fiducials
        self.selectAllButton = qt.QPushButton("Seleccionar Todos")
        self.selectAllButton.connect('clicked(bool)', self.selectAllFiducials) 
        self.layout.addWidget(self.selectAllButton)  

        # Parámetro α (ajustable desde la GUI)
        self.layout.addWidget(qt.QLabel("Ángulo alpha (°):"))
        self.alphaSpinBox = qt.QSpinBox()
        self.alphaSpinBox.setRange(1, 90)
        self.alphaSpinBox.setValue(30)  # valor por defecto
        self.layout.addWidget(self.alphaSpinBox)

        # Botón para exportar CSV
        self.exportButton = qt.QPushButton("Exportar CSV")
        self.exportButton.connect('clicked(bool)', self.onExportButtonClicked) 
        self.layout.addWidget(self.exportButton)

        # Llenar la lista de fiduciales al inicio
        self.populateFiducialList() 

    ##PARA LA SELECCION DE TODOS LOS FIDUCIALS POINTS
    ##unicamente muestra el infoDisplay de la cantidad de puntos seleccionados
    def selectAllFiducials(self):
        """Selecciona automáticamente todos los nodos fiduciales en la escena y los almacena correctamente."""
        if self.fiducialListWidget.model().rowCount() == 0: 
            slicer.util.errorDisplay("No hay puntos fiduciales en la escena.")
            return
        else:
            for i in range(self.fiducialListWidget.model().rowCount()):
                self.fiducialListWidget.item(i).setSelected(True)
            slicer.util.infoDisplay(f"Se han seleccionado {self.fiducialListWidget.model().rowCount()} puntos fiduciales correctamente.")

    ###PARA LA VISUALIZACION DE TODOS LOS PUNTOS PARA PODER HACER LA SELECCION MANUAL 
    def populateFiducialList(self):
        self.fiducialListWidget.clear()
        allNodes = slicer.util.getNodesByClass("vtkMRMLMarkupsFiducialNode") ##RECOGE TODOS LOS FIDUCIALS Y COMPUREBA SI LA NOMENCLATURA ES CORRECTA
        ## SI LA NOMENCLATURA ES CORRECTA LO MUESTRA, SINO NO APARECEN COMO POSIBILIDAD DE EXPORTARLO
        for node in allNodes:
            if not self.is_valid_fiducial(node.GetName()):
                continue #NO EXISTE = SE SALTA EL PUNTO
            item = qt.QListWidgetItem(node.GetName())
            item.setData(qt.Qt.UserRole, node)
            self.fiducialListWidget.addItem(item) ##ANYADE EL PUNTO A LA LISTA 

    def is_valid_fiducial(self, name): ##esto hace que si la nomenclatura no es correcta, directamente ni aparece en la lista de seleccion manual
        return name.startswith(FIDUCIAL_PREFIX) and name[len(FIDUCIAL_PREFIX):].isdigit()

    def onExportButtonClicked(self):
        ##BOTON PARA EXPORTAR, INDEP DE SI HAS SELECCIONADO MANUALMENTE X PUNTOS O SI HAS SELECCIONADO TODOS LOS PUNTOS
        logic = calculateNormalAndValidRangeOrientationLogic() ## LLAMA A LA FUNCION QUE HACE EL CALCULO DE LA NORMAL Y LA OBTENCION DE LAS COORDENADAS
        alpha_value = self.alphaSpinBox.value #obtenemso el angulo alpha establecido por el cirujano

        # Obtener los nodos seleccionados. LOS PUNTOS SEELCCIONADOS ESTAN EN FIDUCIALLISTWIDGET: SE HAN GUARDADO TANTO EN LA SELECCION MANUAL COMO EN LA DE TODOS
        ## SI LA LSITA ESTA VACIA TE INDICA QUE NO HAY PUNTOS SELECCIONADOS, SINO SE CREA EL ARRAY DE PUNTOS SELECCIONADOS*
        selectedFiducials = [self.fiducialListWidget.item(i).data(qt.Qt.UserRole) 
                              for i in range(self.fiducialListWidget.model().rowCount()) 
                              if self.fiducialListWidget.item(i).isSelected()]

        if not selectedFiducials:
            slicer.util.errorDisplay("Por favor, selecciona al menos un conjunto de fiduciales antes de exportar.")
            return

        # Seleccionar la ruta de salida
        output_path = qt.QFileDialog.getSaveFileName(self.parent, "Guardar CSV", os.path.expanduser("~"), "CSV Files (*.csv)")
        if output_path:
            logic.exportFiducialCoordinates(selectedFiducials, output_path, alpha_value)
            slicer.util.infoDisplay(f"Exportado con α = {alpha_value}° en {output_path}")





### 4. LOGICA DEL MODULO (CALCULOS Y GEOMETRIA)
class calculateNormalAndValidRangeOrientationLogic:
    def get_fiducial_nodes(self):
        fiducial_nodes = {}
        for node in slicer.util.getNodesByClass("vtkMRMLMarkupsFiducialNode"):
            name = node.GetName()
            if name.startswith(FIDUCIAL_PREFIX): 
                try:
                    index = int(name.split("_")[-1]) #NOS QUEDAMOS CON EL NUMERO DEL PUNTO COMO INDICE F_8, INDEX = 8
                    fiducial_nodes[index] = node
                except ValueError:
                    continue
        return dict(sorted(fiducial_nodes.items()))

    def get_model_normal(self, modelNode, pointCoords):
        polyData = modelNode.GetPolyData()
        
        # Si el modelo tiene transformaciones, aplicarlas
        transform_node = modelNode.GetParentTransformNode()
        if transform_node:
            transform_matrix = vtk.vtkGeneralTransform()
            transform_node.GetTransformToWorld(transform_matrix)
            transform_filter = vtk.vtkTransformPolyDataFilter()
            transform_filter.SetInputData(polyData)
            transform_filter.SetTransform(transform_matrix)
            transform_filter.Update()
            polyData = transform_filter.GetOutput()
        
        pointLocator = vtk.vtkPointLocator()
        pointLocator.SetDataSet(polyData)
        pointLocator.BuildLocator()
        
        normalArray = polyData.GetPointData().GetNormals()
        if normalArray is None:
            normalGenerator = vtk.vtkPolyDataNormals()
            normalGenerator.SetInputData(polyData)
            normalGenerator.ComputePointNormalsOn()
            normalGenerator.Update()
            normalArray = normalGenerator.GetOutput().GetPointData().GetNormals()
        
        closestPointId = pointLocator.FindClosestPoint(pointCoords)
        normal = np.array(normalArray.GetTuple(closestPointId))
        return normal
    
    def create_reference_lines(self, index, pointCoords, normal, alpha):
        """Crea la línea de la normal y un cono cuya punta está en el fiducial, alineado con la normal"""

        # 1. Línea de la normal y verificar si la linea existe asi no duplica las lineas 
        line_name = f"Normal Line{index}"
        
        try:
            normalLine = slicer.util.getNode(line_name)
            # Si ya existe, actualizamos sus puntos
            normalEnd = pointCoords + (normal * LINE_LENGTH)
            normalLine.SetNthControlPointPositionWorld(0, *pointCoords)
            normalLine.SetNthControlPointPositionWorld(1, *normalEnd)
        except slicer.util.MRMLNodeNotFoundException:
            # Si no existe, la creamos
            normalEnd = pointCoords + (normal * LINE_LENGTH)
            normalLine = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLMarkupsLineNode", line_name)
            normalLine.AddControlPointWorld(vtk.vtkVector3d(*pointCoords))
            normalLine.AddControlPointWorld(vtk.vtkVector3d(*normalEnd))

        # 2. Normalizar dirección
        n = np.array(normal, dtype=float)
        n_norm = np.linalg.norm(n)
        if n_norm == 0.0 or np.isnan(n_norm):
            slicer.util.errorDisplay(f"Normal nula en F_{index} — no se puede crear el cono.")
            return
        normal_unit = n / n_norm

        # 3. Altura del cono (toma de referencia de altura la normal que se genera)
        height = float(LINE_LENGTH)

        # 4. Invertir dirección (rotación 180°) (la rotacion la aplico para que el cono se quede alrededor de la linea normal y no alineada con ella)
        direction_unit = (-normal_unit).tolist()

        # 5. Center = apex - direction*(height/2)
        center = (np.array(pointCoords) - np.array(direction_unit) * (height / 2.0)).tolist()

        # 6. Crear coneSource
        coneSource = vtk.vtkConeSource()
        coneSource.SetHeight(height)
        coneSource.SetAngle(float(alpha))   # semi-apertura
        coneSource.SetResolution(50)
        coneSource.SetCenter(center)
        coneSource.SetDirection(direction_unit)
        coneSource.CappingOn()
        coneSource.Update()

        # 7. Crear modelo en la escena, se comprueba si exsite apra no duplicar 
        cone_name = f"ConeAlpha{index}"
        try:
            coneModel = slicer.util.getNode(cone_name)
            # Si ya existe, solo actualizamos la geometría
            coneModel.SetAndObservePolyData(coneSource.GetOutput())
        except slicer.util.MRMLNodeNotFoundException:
            # Si no existe, lo creamos
            coneModel = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLModelNode", cone_name)
            coneModel.SetAndObservePolyData(coneSource.GetOutput())
            displayNode = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLModelDisplayNode")
            slicer.mrmlScene.AddNode(displayNode)
            coneModel.SetAndObserveDisplayNodeID(displayNode.GetID())
            displayNode.SetOpacity(0.3)
        return coneModel


    def get_line_vector(self, line_name): 
        try:
            node = slicer.util.getNode(line_name)
            p1, p2 = [0, 0, 0], [0, 0, 0]
            node.GetNthControlPointPositionWorld(0, p1)
            node.GetNthControlPointPositionWorld(1, p2)
            return np.array(p2) - np.array(p1)
        except slicer.util.MRMLNodeNotFoundException:
            return None

   # --- NUEVAS FUNCIONES AUXILIARES PARA ROTACIONES REALES ---
    def normalize(self, v):
        v = np.array(v, dtype=float)
        n = np.linalg.norm(v)
        if n == 0 or np.isnan(n):
            return np.array([0.,0.,0.])
        return v / n

    def rotmat_to_euler_zyx(self, R):
        """
        Extrae euler (Z, Y, X) de una matriz de rotación R (3x3) con la convención:
        R = Rz(roll) * Ry(pitch) * Rx(yaw).
        Devuelve (roll, pitch, yaw) en radianes.
        """
        # R es numpy array 3x3 (filas, columnas)
        r20 = R[2,0]
        # pitch = beta
        # r20 = -sin(beta)
        if abs(r20) < 1.0 - 1e-8:
            beta = np.arcsin(-r20)
            cosb = np.cos(beta)
            alpha = np.arctan2(R[1,0]/cosb, R[0,0]/cosb)  # roll (Z)
            gamma = np.arctan2(R[2,1]/cosb, R[2,2]/cosb)  # yaw (X)
        else:
            # Gimbal lock: cos(beta) = 0
            # if r20 == -1 -> beta = pi/2 ; if r20 == 1 -> beta = -pi/2 (consider sign)
            if r20 <= -1.0:
                beta = np.pi/2
            else:
                beta = -np.pi/2
            # set alpha = atan2(-r01, r11) as an arbitrary choice
            alpha = np.arctan2(-R[0,1], R[1,1])
            gamma = 0.0
        return alpha, beta, gamma

    # --- FIN NUEVAS FUNCIONES AUXILIARES ---

    def process_fiducials(self, selected_fiducials, alpha):
        """
        Para cada fiducial:
        - obtenemos la normal (mundo),
        - construimos una base ortonormal (x,y,z) donde z = normal_unit,
        - x e y se alinean con X_global/Y_global tanto como sea posible,
        - formamos R = [x y z] (columnas),
        - extraemos Euler Z->Y->X reales a partir de R,
        - añadimos a output_data roll,pitch,yaw (en grados).
        """
        modelNode = slicer.util.getNode(MODEL_NAME)
        fiducial_nodes = self.get_fiducial_nodes()
        output_data = [["Label", "Roll", "Pitch", "Yaw", "Alpha"]]
        fiducial_positions = {}

        selected_fiducial_indices = set()
        for node in selected_fiducials:
            try:
                name_parts = node.GetName().split("_")
                if len(name_parts) > 1 and name_parts[-1].isdigit():
                    selected_fiducial_indices.add(int(name_parts[-1]))
            except Exception:
                continue

        for index, node in fiducial_nodes.items():
            pos = [0, 0, 0]
            node.GetNthControlPointPositionWorld(0, pos)
            pos = np.array(pos)
            if not np.all(pos == [0, 0, 0]) and not np.isnan(pos).any():
                fiducial_positions[index] = pos

        for fiducial, pointCoords in fiducial_positions.items():
            if fiducial not in selected_fiducial_indices:
                continue

            normal = self.get_model_normal(modelNode, pointCoords)
            if normal is None:
                continue

            # Dibujar lineas y cono (como antes)
            self.create_reference_lines(fiducial, pointCoords, normal, alpha)

            # --- NUEVO: construir base ortonormal alineada a global ---
            z = self.normalize(normal)  # dirección de la normal (efector final)
            X_global = np.array([1., 0., 0.])
            Y_global = np.array([0., 1., 0.])

            # Proyectar X_global sobre el plano perpendicular a z
            x = X_global - np.dot(X_global, z)*z
            if np.linalg.norm(x) < 1e-6:
                # z casi paralelo a X_global -> usar Y_global
                x = Y_global - np.dot(Y_global, z)*z
            x = self.normalize(x)

            # y = z x x
            y = np.cross(z, x)
            y = self.normalize(y)

            # Matriz de rotación del frame local al mundo
            R = np.column_stack((x, y, z))

            # extraer Euler Z->Y->X reales (en radianes)
            roll_rad, pitch_rad, yaw_rad = self.rotmat_to_euler_zyx(R)

            # convertir a grados
            roll_deg = np.degrees(roll_rad)
            pitch_deg = np.degrees(pitch_rad)
            yaw_deg = np.degrees(yaw_rad)

            output_data.append([f"F_{fiducial}", roll_deg, pitch_deg, yaw_deg, alpha])

        return output_data

    ### 5. EXPORTACION DE LOS RESUTLADOS
    def exportFiducialCoordinates(self, selected_fiducials, output_filepath, alpha):
        """Exporta CSV con α, teniendo en cuenta transformaciones activas"""
        try:
            fiducial_coords = {}
            for fiducialNode in selected_fiducials:
                if not isinstance(fiducialNode, slicer.vtkMRMLMarkupsFiducialNode):
                    continue

                # Obtener transformación (si la hay)
                transform_node = fiducialNode.GetParentTransformNode()
                transform_matrix = vtk.vtkGeneralTransform()
                if transform_node:
                    transform_node.GetTransformToWorld(transform_matrix)

                # Tomar posición local
                pos_local = [0, 0, 0]
                fiducialNode.GetNthControlPointPosition(0, pos_local)

                # Convertir a coordenadas mundo si hay transformaciones
                pos_world = [0, 0, 0]
                if transform_node:
                    transform_matrix.TransformPoint(pos_local, pos_world)
                else:
                    pos_world = pos_local

                fiducial_coords[fiducialNode.GetName()] = pos_world

            # Ahora procesamos con normales
            angles_data = self.process_fiducials(selected_fiducials, alpha)

            combined_data = [["Label", "X", "Y", "Z", "Roll", "Pitch", "Yaw", "Alpha", "Boolean"]] 
            for row in angles_data[1:]:
                label, roll, pitch, yaw, alpha_val = row
                if label in fiducial_coords:
                    x, y, z = fiducial_coords[label]
                    combined_data.append([label, x, y, z, roll, pitch, yaw, alpha_val])
            
            # ETIQUETA DE INACTIVIDAD/ACTIVIDAD DE LA HERRAMIENTA (1 en todos menos 0 en el ultimo)
            for i, row in enumerate(combined_data):
                if i == 0:
                    continue  # cabecera ya tiene "Boolean"
                if i == len(combined_data) - 1:
                    row.append(0)  # ultimo fiducial -> 0
                else:
                    row.append(1)  # todos los demas -> 1

            with open(output_filepath, mode='w', newline='') as file:
                writer = csv.writer(file, delimiter=',')
                writer.writerows(combined_data)

            print(f"Exportado con α = {alpha}° a {output_filepath}")

        except Exception as e:
            slicer.util.errorDisplay(f"Error: {str(e)}")





### 6. PRUEBAS ATUOMATIZADAS
#funcion para el reload&test 
"""
En 3D Slicer, cuando desarrollas un módulo, necesitas asegurarte de que:

Se carga correctamente.
Funciona como se espera.
Permite pruebas rápidas sin reiniciar todo Slicer.
- En lugar de cerrar y volver a abrir Slicer, puedes simplemente ejecutar la prueba para verificar si tu módulo se carga bien.
- Si el módulo no se carga correctamente, puedes detectar el problema rápidamente.
- Si otras personas usan tu módulo, puedes asegurarte de que al menos la carga del módulo funciona correctamente antes de distribuirlo.
"""
class calculateNormalAndValidRangeOrientationTest(ScriptedLoadableModuleTest): #al heredar de ScriptedLoadableModuleTest, lo convierte en prueba automatizada dentro de slicer
    def runTest(self):
        self.test_calculateNormalAndValidRangeOrientation() #asegura que la preuba se ejecute cuando el usuario lo solicite

    def test_calculateNormalAndValidRangeOrientation(self):
        self.delayDisplay("Iniciando prueba de calculateNormalAndValidRangeOrientation")
        
        module = slicer.util.getModule("calculateNormalAndValidRangeOrientation") #comprueba que el modulo esta correctamente cargado
        self.assertIsNotNone(module, "El módulo no se ha cargado correctamente.")

        self.delayDisplay("Prueba completada correctamente")
