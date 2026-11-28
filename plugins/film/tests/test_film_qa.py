"""Plugin film: Ruckel-Prüfung und Anschlussvergleich mit künstlichen Bildern."""
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / 'scripts'))

import film_qa as qa  # noqa: E402

try:
    import numpy as np
    from PIL import Image
except ImportError:
    np = None


def texture(h=96, w=128, seed=1):
    rng = np.random.default_rng(seed)
    small = rng.random((h // 4, w // 4))
    return np.kron(small, np.ones((4, 4))) * 255 + rng.random((h, w)) * 20   # weiche Struktur + etwas Rauschen


def shifted(img, dy):
    """Bild um dy Pixel (auch Bruchteile) nach unten verschieben, über den Fourier-Satz."""
    h, w = img.shape
    fy = np.fft.fftfreq(h)[:, None]
    return np.fft.ifft2(np.fft.fft2(img) * np.exp(-2j * np.pi * fy * dy)).real


@unittest.skipIf(np is None, 'numpy und Pillow nicht installiert')
class ShiftTest(unittest.TestCase):
    def test_ganze_und_halbe_pixel(self):
        base = texture()
        for dy in (3, -2, 0.5, 1.3):
            got, dx = qa.shift_between(base, shifted(base, dy))
            self.assertAlmostEqual(abs(got), abs(dy), delta=0.15, msg=f'dy={dy}')
            self.assertAlmostEqual(dx, 0, delta=0.15)
        # Vorzeichen: gleiche Richtung bei gleichem Vorzeichen der Verschiebung
        a, _ = qa.shift_between(base, shifted(base, 2))
        b, _ = qa.shift_between(base, shifted(base, -2))
        self.assertLess(a * b, 0)


@unittest.skipIf(np is None, 'numpy und Pillow nicht installiert')
class JitterTest(unittest.TestCase):
    def frames(self, steps):
        base = texture()
        pos, out = 0.0, [base]
        for s in steps:
            pos += s
            out.append(shifted(base, pos))
        return out

    def test_ruhiger_clip_ist_unauffaellig(self):
        r = qa.analyze(self.frames([0.5] * 24))
        for v in r['regions'].values():
            self.assertFalse(v['zittern'])
            self.assertFalse(v['stoss_am_ende'])

    def test_zittern_wird_erkannt(self):
        r = qa.analyze(self.frames([2.0, -2.0] * 12))
        self.assertTrue(all(v['zittern'] for v in r['regions'].values()))

    def test_stoss_am_ende_wird_erkannt(self):
        r = qa.analyze(self.frames([0.2] * 23 + [6.0]))
        self.assertTrue(all(v['stoss_am_ende'] for v in r['regions'].values()))
        self.assertEqual(r['regions']['mitte']['dy_max_at_pair'], 24)

    def test_regionen_getrennt(self):
        base = texture()
        frames = []
        for i in range(12):
            f = base.copy()
            top = shifted(base, 2.0 * (i % 2))          # nur oben zittert
            f[:32] = top[:32]
            frames.append(f)
        r = qa.analyze(frames)['regions']
        self.assertTrue(r['oben']['zittern'])
        self.assertFalse(r['unten']['zittern'])

    def test_zu_wenig_bilder_und_regionen(self):
        with self.assertRaises(ValueError):
            qa.analyze([texture(), texture()])
        self.assertEqual(qa.parse_region('kopf=0.3,0,0.7,0.3'), ('kopf', (0.3, 0.0, 0.7, 0.3)))
        for bad in ('kopf', 'kopf=0.5,0,0.2,1', 'kopf=0,0,2,1'):
            with self.assertRaises(ValueError):
                qa.parse_region(bad)

    def test_ordner_und_befehlszeile(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            for i, f in enumerate(self.frames([0.5] * 5)):
                Image.fromarray(np.clip(f, 0, 255).astype('uint8')).save(Path(tmp) / f'f{i:03d}.png')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = qa.main(['jitter', tmp, '--region', 'ganz=0,0,1,1'])
            self.assertEqual(code, 0)
            self.assertIn('ganz:', out.getvalue())
            self.assertEqual(qa.main(['jitter', str(Path(tmp) / 'fehlt')]), 1)


@unittest.skipIf(np is None, 'numpy und Pillow nicht installiert')
class CompareTest(unittest.TestCase):
    def test_abweichung_im_richtigen_feld(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = np.full((96, 144, 3), 120, dtype='uint8')
            b = a.copy()
            b[70:96, 0:24] = (255, 0, 0)       # unten links, z. B. andere Schuhfarbe
            pa, pb, out = Path(tmp) / 'a.png', Path(tmp) / 'b.png', Path(tmp) / 'sub' / 'v.png'
            Image.fromarray(a).save(pa)
            Image.fromarray(b).save(pb)
            r = qa.compare(pa, pb, out)
            self.assertTrue(out.is_file())
            self.assertEqual(r['auffaellige_felder'][0]['feld'], '1,4')
            same = qa.compare(pa, pa, Path(tmp) / 'same.png')
            self.assertEqual(same['mean_abweichung'], 0.0)


if __name__ == '__main__':
    unittest.main()
