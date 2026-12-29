"""Exercise both skin projectors with in-memory colour fields, no specimen files."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image


SKILLS = Path(__file__).resolve().parents[1] / 'skills'


def projector(skill, module):
    # Each installation has its own eye_projection module.
    scripts = SKILLS / skill / 'scripts'
    with patch.object(sys, 'path', [str(scripts), *sys.path]), patch.dict(sys.modules):
        sys.modules.pop('eye_projection', None)
        return __import__(module)


skin = projector('build-frog-3d-from-views', 'skin')
scales = projector('build-reptile-3d-from-views', 'scales')
PAIR = [[16, 16, 8, 4, 0, 0.5], [48, 16, 8, 4, 90, 0.5]]


class EyeProjectionTest(unittest.TestCase):
    def test_outer_feather_and_rotation(self):
        for module in (skin, scales):
            weights = module.eye_weights((32, 64), PAIR)
            self.assertEqual(weights[16, [16, 24, 26, 28]].tolist(), [0, 0, 128, 255])
            self.assertEqual(weights[[16, 24, 26, 28], 48].tolist(), [0, 0, 128, 255])
            self.assertEqual(weights[16, 55], 255)
            overlap = module.eye_weights((32, 64), PAIR + [[24, 16, 4, 4, 0, 0.5]])
            self.assertTrue(np.all(overlap <= weights))
            self.assertEqual(overlap[16, 26], 0)
            for bad in ([16, 16, 0, 4, 0, 0.5], [80, 16, 4, 4, 0, 0.5], [1, 2]):
                with self.assertRaises(ValueError):
                    module.eye_weights((32, 64), [bad])

    def test_frog_keeps_alpha_foreground_and_separate_limb_projection(self):
        rgba = np.full((32, 64, 4), 255, np.uint8)
        rgba[:, 2, 3] = 45
        foreground = np.full((32, 64), 255, np.uint8)
        foreground[:, 6] = 0
        data = {'view': rgba, 'matte': foreground}
        view = dict(view='top', image='view', mask='matte',
                    anchors=[[0, 0, 0, 0], [0, 1, 0, 31], [1, 0, 63, 0]])
        with patch.object(Image, 'open', lambda p: Image.fromarray(data[p.name])):
            body = skin.Source(dict(view, exclude_eyes=PAIR), Path('.'))
            limb = skin.Source(dict(view, regions=['fore']), Path('.'))
        self.assertEqual(body.rgba[16, [2, 6, 16, 26, 48], 3].tolist(), [45, 0, 0, 128, 0])
        self.assertEqual(limb.rgba[16, [2, 6, 16, 26, 48], 3].tolist(), [45, 0, 255, 255, 255])

    def test_reptile_excludes_both_irises_before_filtering(self):
        field = np.full((32, 64, 3), [45, 125, 80], np.uint8)
        field[14:19, 14:19] = field[14:19, 46:51] = [210, 15, 10]
        cfg = {'views': {'top': 'pair', 'side': 'other'}, 'exclude_eyes': {'top': PAIR}}
        with patch.object(Image, 'open', lambda p: Image.fromarray(field)):
            photos = scales.reference(cfg, Path('.'))
        scale = 1344 / field.shape[1]
        x, y = np.array([16, 48, 32]) * scale, np.full(3, 16 * scale)
        np.testing.assert_allclose(photos['top'](x, y), [[45, 125, 80]] * 3)
        self.assertGreater(photos['side'](x, y)[0, 0], 200)
        with self.assertRaises(ValueError):
            scales.reference(dict(cfg, exclude_eyes={'wrong_view': PAIR}), Path('.'))


if __name__ == '__main__':
    unittest.main()
