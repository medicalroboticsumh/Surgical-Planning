# Surgical-Planning
Extensión personalizada de 3D Slicer compuesta por 2 módulos, ambos enfocados en la planificación quirúrgica de una trayectoria.

**ImportFiducialCoordiantes (Versión simple)**
Este módulo muestra una interfaz en 3D Slicer que permite seleccionar los fiduciales (puntos) con los que se va a trabajar y 
exportar sus coordenadas a un archivo .csv.

El módulo contempla las posibles transformaciones aplicadas a los nodos fiduciales o al sistema de referencia de la escena, 
de manera que las coordenadas exportadas correspondan a la posición real en el espacio mundo.

El resultado es un archivo CSV con los datos separados por comas (formato que facilita su posterior carga en Matlab u otros 
entornos de análisis), con el siguiente formato: F_label,X,Y,Z


**calculateNormalAndValidRangeOrientation: (Versión avanzada)**
Este modulo muestra una interfaz en 3D Slicer que permite seleccionar los fiduciales (puntos) con los que se va a trabajar, 
ademas de indicar manualmente el angulo maximo (en grados) que se considera valido para la trayectoria de entrada del efector final.

El modulo tiene en cuenta las posibles transformaciones aplicadas tanto a los modelos o fiduciales como al sistema de referencia de 
la escena, con el fin de realizar un calculo correcto de las normales y una representacion adecuada de los conos resultantes (definidos por 
la amplitud maxima del angulo establecido por el experto en la interfaz).

El resultado de este modulo es un archivo .csv con los datos separados por comas (delimitador que facilita su posterior carga en Matlab), 
con el siguiente formato: F_num, X, Y, Z, roll (giro sobre Z), pitch (giro sobre Y), yaw (giro sobre X), anguloValido (grados), 0/1 
El ultimo valor corresponde a un booleano que indica si la trayectoria se considera inactiva (0) o activa (1) para la herramienta ubicada en el 
efector final del robot.

En VTK, la función que extrae “Euler angles” utiliza la misma convención que los ángulos roll-pitch-yaw usados en robótica: son rotaciones intrínsecas (móviles) aplicadas sobre 
los ejes del propio objeto. Por tanto, aunque VTK los llame Euler, en realidad corresponden exactamente a RPY reales y son totalmente compatibles con robots, MATLAB y 3D Slicer.
 No estás obteniendo ángulos respecto a ejes globales ni un sistema fijo, sino las rotaciones móviles correctas.
