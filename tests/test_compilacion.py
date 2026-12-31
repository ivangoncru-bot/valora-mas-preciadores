import os
import unittest

class TestEntryPoint(unittest.TestCase):
    """
    Suite de pruebas para validar la integridad de la arquitectura antes del despliegue.
    Garantiza que los archivos vitales de arranque estén en las rutas correctas.
    """
    
    def test_main_py_exists(self):
        """
        Valida dinámicamente la existencia de main.py en la raíz del proyecto 
        para prevenir fallos silenciosos en la compilación con PyInstaller.
        """
        # Escala un nivel arriba desde la carpeta /tests para llegar a la raíz del proyecto
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        main_path = os.path.join(project_root, "main.py")
        
        self.assertTrue(
            os.path.exists(main_path), 
            "Fallo crítico: El archivo main.py no se encontró en la raíz del proyecto. El ejecutable fallará al abrirse."
        )

if __name__ == '__main__':
    unittest.main()