import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app


class StorageTests(unittest.TestCase):
    def test_read_only_and_legacy(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            root=Path(tmp)
            locked=root/'locked'
            locked.write_text('not writable as a directory')
            with patch.dict(os.environ,MECH_HOME='',LOCALAPPDATA=str(root/'local')), \
                    patch.object(app.engine,'BASE',root/'portable'), \
                    patch.object(Path,'home',return_value=locked):
                self.assertEqual(app.storage(),root/'portable/UserData')
                with patch.object(app.engine,'BASE',locked):
                    self.assertEqual(app.storage(),root/'local/MechStudio')
                with patch.object(Path,'home',return_value=root):
                    (root/'MechStudio/projects').mkdir(parents=True)
                    self.assertEqual(app.storage(),root/'MechStudio')
                with self.assertRaisesRegex(OSError,'无法写入项目目录'):
                    app.choose_home([locked])


if __name__=='__main__':
    unittest.main()
