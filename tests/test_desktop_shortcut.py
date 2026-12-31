import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.logic import desktop_shortcut as ds


class FakeResult:
    returncode = 0
    stderr = ""


def fake_runner_factory(calls):
    def runner(cmd, **kwargs):
        calls.append((cmd, kwargs))
        path = kwargs["env"]["PRECIADORES_SHORTCUT_PATH"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"LNK")
        return FakeResult()
    return runner


class DesktopShortcutTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desktop = os.path.join(self.tmp.name, "OneDrive", "Escritorio")
        self.install = os.path.join(self.tmp.name, "ValoraMas_Preciadores")
        os.makedirs(self.install)
        self.exe = os.path.join(self.install, "ValoraMas_Preciadores.exe")
        open(self.exe, "wb").close()
        self.icon = os.path.join(self.install, "icon.ico")
        open(self.icon, "wb").close()
        self.calls = []
        self.runner = fake_runner_factory(self.calls)

    def tearDown(self):
        self.tmp.cleanup()

    def ensure(self, exe=None):
        return ds.ensure_shortcut_on_first_run(
            exe or self.exe, icon_path=self.icon, marker_dir=self.install,
            desktop=self.desktop, runner=self.runner, platform_name="win32")

    def test_crea_en_escritorio_real_con_icono_y_sin_duplicar(self):
        path = self.ensure()
        self.assertEqual(path, os.path.join(self.desktop, ds.SHORTCUT_NAME))
        self.assertTrue(os.path.isfile(path))
        env = self.calls[0][1]["env"]
        self.assertEqual(env["PRECIADORES_SHORTCUT_TARGET"], self.exe)
        self.assertEqual(env["PRECIADORES_SHORTCUT_WORKDIR"], self.install)
        self.assertEqual(env["PRECIADORES_SHORTCUT_ICON"], f"{self.icon},0")
        # Segunda ejecución: actualiza el mismo .lnk, no crea otro.
        self.ensure()
        self.assertEqual(os.listdir(self.desktop), [ds.SHORTCUT_NAME])

    def test_si_usuario_lo_borra_no_se_recrea(self):
        path = self.ensure()
        os.remove(path)
        self.assertIsNone(self.ensure())
        self.assertFalse(os.path.exists(path))

    def test_carpeta_copiada_a_otra_compu_si_lo_crea(self):
        path = self.ensure()
        os.remove(path)
        other_exe = os.path.join(self.tmp.name, "otra", "ValoraMas_Preciadores.exe")
        os.makedirs(os.path.dirname(other_exe))
        open(other_exe, "wb").close()
        self.assertEqual(self.ensure(other_exe), path)
        self.assertTrue(os.path.isfile(path))
        marker = json.load(open(os.path.join(self.install, ds.MARKER_NAME)))
        self.assertEqual(marker["target"], other_exe)

    def test_fuera_de_windows_no_hace_nada(self):
        self.assertIsNone(ds.ensure_desktop_shortcut(
            self.exe, desktop=self.desktop, runner=self.runner,
            platform_name="linux"))
        self.assertEqual(self.calls, [])

    def test_fallo_se_reporta_y_no_deja_marcador(self):
        class Fail:
            returncode = 1
            stderr = "denegado"
        with self.assertRaises(OSError):
            ds.ensure_shortcut_on_first_run(
                self.exe, marker_dir=self.install, desktop=self.desktop,
                runner=lambda cmd, **kw: Fail(), platform_name="win32")
        self.assertFalse(os.path.exists(
            os.path.join(self.install, ds.MARKER_NAME)))

    def test_escritorio_onedrive_en_espanol(self):
        env = {"OneDrive": os.path.join(self.tmp.name, "OneDrive"),
               "USERPROFILE": self.tmp.name}
        # Sin carpeta conocida/registro (Linux), cae a OneDrive\Desktop;
        # en Windows manda FOLDERID_Desktop, que ya resuelve Escritorio.
        self.assertIn(ds.desktop_dir(env), (
            os.path.join(env["OneDrive"], "Desktop"),
            os.path.join(env["OneDrive"], "Escritorio")))


if __name__ == "__main__":
    unittest.main()
