
'''
Este módulo muestra una interfaz en 3D Slicer que permite seleccionar los fiduciales (puntos) con los que se va a trabajar y 
exportar sus coordenadas a un archivo .csv.

El módulo contempla las posibles transformaciones aplicadas a los nodos fiduciales o al sistema de referencia de la escena, 
de manera que las coordenadas exportadas correspondan a la posición real en el espacio mundo.

El resultado es un archivo CSV con los datos separados por comas (formato que facilita su posterior carga en Matlab u otros 
entornos de análisis), con el siguiente formato:
'''
# -------------------------------
# Importaciones necesarias
# -------------------------------
#
import os
import csv
import slicer
import vtk
import re
from slicer.ScriptedLoadableModule import *
import qt
import unittest

FIDUCIAL_PREFIX = "F_"

#
# -------------------------------
# Clase principal del módulo
# -------------------------------
#
class ImportFiducialsCoordinates(ScriptedLoadableModule):
    """Define información del módulo"""
    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "Import Fiducial Coordinates"
        self.parent.categories = ["SurgicalPlanning"]
        self.parent.contributors = ["Marina Poveda-Perez"]
        self.parent.helpText = "Este módulo exporta las coordenadas de fiduciales en la escena a CSV."
        self.parent.acknowledgementText = "Basado en ImportCoordenadasPuntosSlicer.py"

        # Especificar el icono
        iconPath = os.path.join(os.path.dirname(__file__), 'Resources/Icons', 'ImportFiducialsCoordinates.png')
        if os.path.exists(iconPath):  # Verificar que el archivo existe
            self.parent.icon = qt.QIcon(iconPath)
        else:
            print(f"Advertencia: El ícono no se encontró en {iconPath}")


#
# -------------------------------
# Interfaz gráfica (Widget)
# -------------------------------
#
class ImportFiducialsCoordinatesWidget(ScriptedLoadableModuleWidget):
    """Define la interfaz gráfica del módulo"""
    def setup(self): #aqui se definen los botones
        ScriptedLoadableModuleWidget.setup(self)

       # Crear el selector de fiduciales manualmente usando QListWidget
        self.fiducialListWidget = qt.QListWidget()
        self.fiducialListWidget.setSelectionMode(qt.QAbstractItemView.MultiSelection)
        self.layout.addWidget(self.fiducialListWidget)

        # Botón para actualizar la lista de fiduciales
        self.refreshButton = qt.QPushButton("Actualizar Lista de Fiduciales")
        self.refreshButton.connect('clicked(bool)', self.populateFiducialList)
        self.layout.addWidget(self.refreshButton)

        # Botón para seleccionar todos los fiducials
        self.selectAllButton = qt.QPushButton("Seleccionar Todos") #tmb te lo esta cogiendo aqui 
        self.selectAllButton.connect('clicked(bool)', self.selectAllFiducials)
        self.layout.addWidget(self.selectAllButton)  # ¡Agregarlo al layout también!

        # Botón para exportar CSV
        self.exportButton = qt.QPushButton("Exportar CSV")#lo pones desde aqui y no desde la QtDesigner
        self.exportButton.connect('clicked(bool)', self.onExportButtonClicked)
        self.layout.addWidget(self.exportButton)

        # Llenar la lista de fiduciales al inicio
        self.populateFiducialList()

    #
    # --- Funciones de interfaz ---
    #
    ##PARA LA SELECCION DE TODOS LOS FIDUCIALS POINTS
    def selectAllFiducials(self):
        """Selecciona automáticamente todos los nodos fiduciales en la escena y los almacena correctamente."""
        if self.fiducialListWidget.model().rowCount() == 0:
            slicer.util.errorDisplay("No hay puntos fiduciales en la escena.")
            return
        else:
            for i in range(self.fiducialListWidget.model().rowCount()):
                self.fiducialListWidget.item(i).setSelected(True)
            slicer.util.infoDisplay(f"Se han seleccionado {self.fiducialListWidget.model().rowCount()} puntos fiduciales correctamente.")

    ###PARA LA SELECCION MANUAL
    def populateFiducialList(self):
        self.fiducialListWidget.clear()
        allNodes = slicer.util.getNodesByClass("vtkMRMLMarkupsFiducialNode")
        for node in allNodes:
            if not self.is_valid_fiducial(node.GetName()):
                continue
            item = qt.QListWidgetItem(node.GetName())
            item.setData(qt.Qt.UserRole, node)
            self.fiducialListWidget.addItem(item)

    def is_valid_fiducial(self, name): ##esto hace que si la nomenclatura no es correcta, directamente ni aparece en la lista de seleccion manual
        return name.startswith(FIDUCIAL_PREFIX) and name[len(FIDUCIAL_PREFIX):].isdigit()

    """
    def populateFiducialList(self):
        ##Llena la QListWidget solo con nodos fiduciales.
        self.fiducialListWidget.clear()
        allNodes = slicer.util.getNodesByClass("vtkMRMLMarkupsFiducialNode")
        
        for node in allNodes:
            item = qt.QListWidgetItem(node.GetName())
            item.setData(qt.Qt.UserRole, node)  # Guardar el nodo correctamente
            self.fiducialListWidget.addItem(item)
    """
    def onExportButtonClicked(self):
        logic = ImportFiducialCoordinatesLogic()

        # Obtener los nodos seleccionados
        selectedFiducials = [self.fiducialListWidget.item(i).data(qt.Qt.UserRole) 
                              for i in range(self.fiducialListWidget.model().rowCount()) 
                              if self.fiducialListWidget.item(i).isSelected()]

        if not selectedFiducials:
            slicer.util.errorDisplay("Por favor, selecciona al menos un conjunto de fiduciales antes de exportar.")
            return

        # Seleccionar la ruta de salida
        output_path = qt.QFileDialog.getSaveFileName(self.parent, "Guardar CSV", os.path.expanduser("~"), "CSV Files (*.csv)")
        if output_path:
            logic.exportFiducialCoordinates(selectedFiducials, output_path)
            slicer.util.infoDisplay(f"Has seleccionado {len(selectedFiducials)} puntos.\nCoordenadas exportadas a:\n{output_path}")


#
# -------------------------------
# Lógica del módulo
# -------------------------------
#
class ImportFiducialCoordinatesLogic(ScriptedLoadableModuleLogic):
    """Implementa la lógica del módulo"""
    def exportFiducialCoordinates(self, fiducialNodes, output_filepath):
        try:
            fiducials = []
            
            for fiducialNode in fiducialNodes:
                # Validar que el nodo es de tipo correcto
                if not isinstance(fiducialNode, slicer.vtkMRMLMarkupsFiducialNode):
                    print(f"Nodo ignorado: {fiducialNode.GetName()} (no es un fiducial)")
                    continue  # Saltar nodos incorrectos
                
                # Verificar si el nodo tiene una transformación
                transform_node = fiducialNode.GetParentTransformNode()
                transform_matrix = vtk.vtkGeneralTransform()
                if transform_node:
                    transform_node.GetTransformToWorld(transform_matrix)
                
                for i in range(fiducialNode.GetNumberOfControlPoints()):
                    label = fiducialNode.GetNthFiducialLabel(i)  
                    ##quiero que extraiga la etiqueta F_8 (y no F_8-1) AQUI SE MODIFICARA LO DEL FORMATO DE DATOS DEL CIRUJANO
                    match = re.match(r"(F_\d+)", label)
                    if match:
                        label=match.group(1) #F_8

                    pos = [0, 0, 0]
                    fiducialNode.GetNthControlPointPosition(i, pos)
                    
                    # Aplicar transformación si el nodo tiene una
                    if transform_node:
                        transformed_pos = [0, 0, 0]
                        transform_matrix.TransformPoint(pos, transformed_pos)
                        pos = transformed_pos

                    fiducials.append((label, pos[0], pos[1], pos[2]))  # Almacenar correctamente
            #  Ordenar correctamente los puntos por número
            fiducials.sort(key=lambda item: int(item[0].split("_")[1]))  

            # Guardar en CSV
            with open(output_filepath, mode='w', newline='') as file:
                writer = csv.writer(file, delimiter=',')
                writer.writerow(["Label", "X", "Y", "Z"])
                for label, x, y, z in fiducials:
                    writer.writerow([label, x, y, z])

            print(f"Fiduciales exportados a: {output_filepath}")
        except Exception as e:
            slicer.util.errorDisplay(f"Error al exportar: {str(e)}")


#
# -------------------------------
# Pruebas del módulo
# -------------------------------
#
class ImportFiducialsCoordinatesTest(ScriptedLoadableModuleTest): 
    def runTest(self):
        self.test_ImportFiducialsCoordinates()

    def test_ImportFiducialsCoordinates(self):
        self.delayDisplay("Iniciando prueba de ImportFiducialsCoordinates")
        
        # Aquí puedes agregar una prueba básica
        module = slicer.util.getModule("ImportFiducialsCoordinates")
        self.assertIsNotNone(module, "El módulo no se ha cargado correctamente.")

        self.delayDisplay("Prueba completada correctamente")
