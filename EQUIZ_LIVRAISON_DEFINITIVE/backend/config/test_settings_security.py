import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Ajouter le répertoire backend au path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# On ne peut pas facilement importer settings_test s'il lève des exceptions à l'import
# Donc on va tester la logique en simulant les variables d'environnement

class SettingsSecurityTests(unittest.TestCase):
    def setUp(self):
        self.env_patcher = patch.dict(os.environ, {
            "EQUIZ_TEST_DB_NAME": "equiz_test",
            "EQUIZ_TEST_DB_USER": "equiz_test_user",
            "EQUIZ_TEST_DB_PASSWORD": "password",
            "EQUIZ_TEST_DB_HOST": "127.0.0.1",
            "EQUIZ_TEST_DB_PORT": "55432",
            "DJANGO_SECRET_KEY": "test-key"
        })
        self.env_patcher.start()

    def tearDown(self):
        self.env_patcher.stop()

    def test_rejection_of_remote_host(self):
        """Vérifie que le mécanisme rejette un hôte différent de 127.0.0.1."""
        with patch("dotenv.load_dotenv"):  # Empêcher le chargement du fichier .env.test réel
            with patch.dict(os.environ, {"EQUIZ_TEST_DB_HOST": "db.supabase.com"}):
                with self.assertRaisesRegex(RuntimeError, "Hôte de base de test invalide"):
                    # On simule l'exécution du code de settings_test
                    import importlib
                    import config.settings_test
                    importlib.reload(config.settings_test)

    def test_rejection_of_wrong_port(self):
        """Vérifie que le mécanisme rejette un port différent de 55432."""
        with patch("dotenv.load_dotenv"):
            with patch.dict(os.environ, {"EQUIZ_TEST_DB_PORT": "5432"}):
                with self.assertRaisesRegex(RuntimeError, "Port de base de test invalide"):
                    import importlib
                    import config.settings_test
                    importlib.reload(config.settings_test)

    def test_rejection_of_wrong_db_name(self):
        """Vérifie que le mécanisme rejette un nom de base inattendu."""
        with patch("dotenv.load_dotenv"):
            with patch.dict(os.environ, {"EQUIZ_TEST_DB_NAME": "other_db"}):
                with self.assertRaisesRegex(RuntimeError, "Nom de base de test invalide"):
                    import importlib
                    import config.settings_test
                    importlib.reload(config.settings_test)

    def test_rejection_of_supabase_config(self):
        """Vérifie que le mécanisme rejette si DB_HOST (dev) contient supabase."""
        with patch("dotenv.load_dotenv"):
            with patch.dict(os.environ, {"DB_HOST": "xyz.supabase.co"}):
                # On simule l'exécution de la protection anti-Supabase
                # en ajoutant 'test' à sys.argv
                with patch.object(sys, 'argv', ['manage.py', 'test']):
                    with self.assertRaisesRegex(RuntimeError, "configuration Supabase distante détectée"):
                        import importlib
                        import config.settings_test
                        importlib.reload(config.settings_test)

if __name__ == "__main__":
    unittest.main()
