import sys
from pathlib import Path
import tempfile
import unittest

from skill_init import path_value
from skill_lock import safe_path
from skill_workflow import unlinked


@unittest.skipUnless(sys.platform == 'darwin', 'Exercises the macOS system directory aliases')
class MacTempPathTests(unittest.TestCase):
    def test_system_alias_and_nested_user_link(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as folder:
            root = Path(folder)
            real = root/'real'
            real.mkdir()
            child_link = root/'linked'
            child_link.symlink_to(real, target_is_directory=True)
            for validate in (path_value, safe_path, unlinked):
                with self.subTest(validate=validate.__name__):
                    self.assertEqual(validate(real), real.resolve())
                    with self.assertRaises(ValueError):
                        validate(child_link/'new.json')
