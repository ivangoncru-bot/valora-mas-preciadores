import os, unittest
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class InstallerTests(unittest.TestCase):
    def test_iss(self):
        t=open(os.path.join(ROOT,'installer.iss'),encoding='utf-8').read()
        for s in ['PrivilegesRequired=lowest','{localappdata}\\Programs\\ValoraMas_Preciadores','desktopicon','onlyifdoesntexist','uninsneveruninstall','UninstallDisplayIcon','OutputBaseFilename']:
            self.assertIn(s,t)
    def test_compilar_busca_inno(self):
        t=open(os.path.join(ROOT,'compilar.py'),encoding='utf-8').read()
        self.assertIn('_find_iscc',t); self.assertIn('--no-installer',t); self.assertIn('installer.iss',t)
if __name__=='__main__': unittest.main()

class TestIconoEtiqueta(unittest.TestCase):
    def test_icono_ico_png_y_referencias(self):
        from PIL import Image
        ico=Image.open(os.path.join(ROOT,'assets','icon.ico'))
        self.assertTrue({16,32,48,256}.issubset({s[0] for s in ico.info.get('sizes',[])}))
        png=Image.open(os.path.join(ROOT,'assets','icon.png'))
        self.assertEqual(png.size,(1024,1024))
        for f in ['ValoraMas_Preciadores.spec','installer.iss','compilar.py']:
            self.assertIn('icon.ico',open(os.path.join(ROOT,f),encoding='utf-8').read())
