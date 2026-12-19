"""Çalıştırma: python -m unittest -v"""
import math
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

import demo
import psi


def tel(i):
    return f"0555{i:07d}"


class Testler(unittest.TestCase):
    def test_normalize(self):
        for yazim in ["0532 123 45 67", "+90 (532) 123-4567", "5321234567", "00905321234567"]:
            self.assertEqual(psi.normalize(yazim), "905321234567")
        for bozuk in ["", "0212 123 45 67", "532123456", "05321234567890", "abc05321234567",
                      "+05321234567", "0532123456٧", None, 5321234567]:
            with self.assertRaises(ValueError):
                psi.normalize(bozuk)

    def test_grup(self):
        q = (psi.P - 1) // 2
        self.assertEqual(psi.P.bit_length(), 2048)
        self.assertEqual(pow(2, psi.P - 1, psi.P), 1)
        self.assertEqual(pow(3, q - 1, q), 1)
        self.assertEqual(pow(psi.gruba_hashle("x"), q, psi.P), 1)  # altgrupta

    def test_gurultusuz_tam_sayim(self):
        for a, b, beklenen in [((0, 20), (15, 40), 5), ((0, 5), (5, 9), 0), ((0, 5), (0, 5), 5), ((0, 0), (0, 3), 0)]:
            sonuc = psi.calistir(map(tel, range(*a)), map(tel, range(*b)), epsilon=None)
            self.assertEqual(sonuc[:2], (beklenen, beklenen))

    def test_farkli_yazimlar_ve_tekrarlar(self):
        self.assertEqual(psi.calistir(["0532 123 45 67", "+905321234567"], ["5321234567"], None)[0], 1)

    def test_gurultu_gercekten_kuklalarla_tasiniyor(self):
        """Banka tam olarak kesişim + z görür; firma, bankanın gürültüsünü görür; uzunluk z'yi sızdırmaz."""
        g = psi.Gurultu(1.0, 1e-3)
        for _ in range(8):
            b, f = psi.Banka(map(tel, range(10)), g), psi.Firma(map(tel, range(6, 18)), g)
            m2, m3 = f.adim2(b.adim1())
            self.assertEqual(b.adim3(m2, m3), 4 + f.z)
            self.assertEqual((len(m2), len(m3)), (10 + 2 * g.t, 12 + 2 * g.t))
            with mock.patch.object(g, "ornekle", return_value=3):
                m4 = b.adim4()
            self.assertEqual(m4, b.sonuc + 3)
            self.assertEqual(f.adim5(m4), 4 + 3)

    def test_orneklenen_gurultu_dagilima_uyuyor(self):
        g = psi.Gurultu(0.5)
        z = [g.ornekle() for _ in range(20000)]
        self.assertLess(abs(sum(z) / len(z)), 0.15)  # ortalamanın standart hatası ~0.02
        self.assertAlmostEqual(z.count(0) / len(z), g.agirlik[g.t] / sum(g.agirlik), delta=0.03)

    def test_sira_korunmuyor(self):
        girdi = [psi.gruba_hashle(str(i)) for i in range(50)]
        cikti = psi.maskele(girdi, 3)
        sirali = [pow(x, 3, psi.P) for x in girdi]
        self.assertNotEqual(cikti, sirali)
        self.assertEqual(sorted(cikti), sorted(sirali))

    def test_dp_tanimi(self):
        """Komşu girdiler (sayı 1 kayar) için (ε, δ) koşulu, dağılımın tamamında hesaplanır."""
        for eps in (0.1, 0.5, 1.0):
            g = psi.Gurultu(eps)
            top = sum(g.agirlik)
            p = [0.0] + [w / top for w in g.agirlik] + [0.0]
            for kay in (1, -1):
                q = p[kay:] + [0.0] if kay == 1 else [0.0] + p[:-1]
                fazla = sum(max(0.0, x - math.exp(eps) * y) for x, y in zip(p, q))
                self.assertLessEqual(fazla, 1e-6 + 1e-12)

    def test_yeni_oturumda_maske_degisir(self):
        m1 = psi.Banka([tel(1)], psi.Gurultu(None)).adim1()
        m2 = psi.Banka([tel(1)], psi.Gurultu(None)).adim1()
        self.assertFalse(set(m1) & set(m2))

    def test_butce(self):
        butce = psi.Butce(0.2, 0.02)
        for _ in range(2):
            psi.calistir([tel(1)], [tel(1)], 0.1, 0.01, [butce])
        with self.assertRaises(PermissionError):
            psi.calistir([tel(1)], [tel(1)], 0.1, 0.01, [butce])
        self.assertEqual((butce.kalan, butce.kalan_delta), (0, 0))

    def test_red_iki_tarafin_da_butcesini_korur(self):
        for diger in (psi.Butce(0.05), psi.Butce(0.5, 1e-7)):
            banka = psi.Butce(0.5)
            once = (diger.kalan, diger.kalan_delta)
            with self.assertRaises(PermissionError):
                psi.calistir([], [], 0.1, butceler=[banka, diger])
            self.assertEqual((banka.kalan, banka.kalan_delta), (0.5, 5e-6))
            self.assertEqual((diger.kalan, diger.kalan_delta), once)

    def test_gecersiz_sorguda_harcama_yok(self):
        b = psi.Butce(0.5)
        for e, d in [(-0.1, 1e-6), (math.nan, 1e-6), (math.inf, 1e-6), (None, 1e-6),
                     (0.1, 0), (0.1, math.nan), (0.1, 1)]:
            with self.assertRaises(ValueError):
                psi.calistir([], [], e, d, [b])
        with self.assertRaises(ValueError):
            psi.calistir([], ["a"], 0.1, butceler=[b])
        with self.assertRaises(ValueError):
            psi.calistir([], [], 0.1, butceler=[b, b])
        with self.assertRaises(ValueError):
            psi.calistir([], [], 0.1)
        self.assertEqual((b.kalan, b.kalan_delta), (0.5, 5e-6))

    def test_butce_sinirlari(self):
        for v in (-1, math.inf, math.nan, True):
            with self.assertRaises(ValueError):
                psi.Butce(v)
            with self.assertRaises(ValueError):
                psi.Butce(1, v)
        b = psi.Butce(0.5)
        for v in (-0.1, 0, math.nan):
            with self.assertRaises(ValueError):
                b.harca(v)
        with self.assertRaises(PermissionError):
            b.harca(0.50000000001)
        for _ in range(5):
            b.harca(0.1)
        with self.assertRaises(PermissionError):
            b.harca(1e-12, 1e-12)
        self.assertEqual((b.kalan, b.kalan_delta), (0, 0))

    def test_es_zamanli_butce(self):
        b = psi.Butce(0.5)

        def sorgu(_):
            try:
                b.harca(0.1)
                return True
            except PermissionError:
                return False

        with ThreadPoolExecutor(max_workers=8) as havuz:
            self.assertEqual(sum(havuz.map(sorgu, range(20))), 5)

    def test_uc_degerler_ve_ozet(self):
        t = psi.Gurultu(1, 0.01).t
        for z in (-t, 0, t):
            with mock.patch.object(psi.Gurultu, "ornekle", side_effect=[z, -z]):
                sonuc = psi.calistir([tel(1)], [tel(1), tel(2)], 1, 0.01, [psi.Butce(1, 0.01)])
            self.assertEqual(sonuc, (1 + z, 1 - z, (1 + 2*t, 1 + 2*t, 2 + 2*t)))

    def test_ornekleyici_sinirlari(self):
        g = psi.Gurultu(0.1)
        self.assertEqual(g.t, 109)
        self.assertLessEqual(g.delta, 1e-6)
        self.assertEqual(g.agirlik, g.agirlik[::-1])
        with mock.patch("secrets.randbelow", side_effect=[0, sum(g.agirlik) - 1]):
            self.assertEqual((g.ornekle(), g.ornekle()), (-109, 109))
        with self.assertRaises(ValueError):
            psi.Gurultu(1e-12, 1e-12)

    def test_demo_verisi(self):
        a, b = demo.veri_uret()
        self.assertEqual((len(set(a)), len(set(b)), len(set(a) & set(b))), (1000, 800, 240))
        with self.assertRaises(ValueError):
            demo.veri_uret(3, 1, 2)

    def test_tekrar_dagilimi(self):
        with mock.patch.object(demo, "DELTA", 0.3):
            g = psi.Gurultu(0.5, demo.DELTA)
            p = (1 + g.agirlik[g.t] / sum(g.agirlik)) / 2
            self.assertAlmostEqual(demo.basari(0.5, 1), p)
            self.assertAlmostEqual(demo.basari(0.5, 2), p)
            self.assertAlmostEqual(demo.basari(0.5, 3), 3*p*p - 2*p**3)
        self.assertAlmostEqual(demo.basari(0.1, 5), 0.547, delta=0.001)


if __name__ == "__main__":
    unittest.main()
