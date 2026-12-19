"""Sentetik verilerle hash paylaşımı, PSI, fark deneyi ve gizlilik bütçesi.

Çalıştırma: python demo.py         Grafikler için: python -m pip install matplotlib
"""
import hashlib
import math
import random
import sys
import time

import psi

EPS, DELTA = 0.1, 1e-6
TEKRARLAR = (1, 5, 25, 101)
EPSILONLAR = (0.1, 0.5, 1.0)


def baslik(metin):
    print(f"\n{'=' * 78}\n{metin}\n{'=' * 78}")


def veri_uret(banka_n=1000, firma_n=800, ortak_n=240):
    if not 0 <= ortak_n <= min(banka_n, firma_n):
        raise ValueError("Ortak sayı iki listenin de sınırları içinde olmalı")
    # Sabit tohum yalnızca sentetik verilerde ve istatistik deneyinde kullanılır.
    rnd = random.Random(2026)
    hepsi = [f"90555{i:07d}" for i in rnd.sample(range(10**7), banka_n + firma_n - ortak_n)]
    banka, firma = hepsi[:banka_n], hepsi[banka_n - ortak_n:]
    rnd.shuffle(banka)
    rnd.shuffle(firma)
    return banka, firma


def sahne1_hash(banka, firma):
    baslik("1) NAİF YÖNTEM | Hash paylaşımı hangi bilgiyi açığa çıkarır?")
    # Yalnızca demoda zaten elde bulunan iki sentetik listenin eşitlik testi.
    def ozet(numara):
        return hashlib.sha256(psi.normalize(numara).encode("ascii")).digest()

    firma_ozetleri = {ozet(x) for x in firma}
    satirlar = [i for i, x in enumerate(banka, 1) if ozet(x) in firma_ozetleri]
    print(f"Banka kendi listesinde eşleşen {len(satirlar)} satırı belirleyebildi.")
    print(f"İlk üç satır numarası {satirlar[:3]}. Hedef yalnızca toplamı öğrenmekti.")


def sahne2_psi(banka, firma):
    baslik("2) PSI-Cardinality + DP | Tek sorgu")
    gercek = len(set(map(psi.normalize, banka)) & set(map(psi.normalize, firma)))
    g = psi.Gurultu(EPS, DELTA)
    print(f"Banka {len(banka)}, firma {len(firma)} kayıt. ε = {EPS}, δ = {DELTA}, ek kayıt = {2 * g.t}")
    bas = time.perf_counter()
    b, f, (n1, n2, n3) = psi.calistir(banka, firma, EPS, DELTA, [psi.Butce(EPS, DELTA)])
    sure = time.perf_counter() - bas
    print(f"Adım 1  Banka → Firma   | Maskeli banka listesi ({n1} eleman)")
    print(f"Adım 2  Firma → Banka   | Karıştırılmış listeler ({n2} ve {n3} eleman)")
    print(f"Adım 3  Bankanın sonucu | Kesişim + firmanın gürültüsü = {b}")
    print("Adım 4  Banka → Firma   | Banka kendi gürültüsünü ekler. Ara değer kaydedilmez.")
    print(f"Adım 5  Firmanın sonucu | Kesişim + bankanın gürültüsü = {f}")
    print(f"Simülatörün karşılaştırma değeri {gercek}. Süre {sure:.1f} sn.")
    print("İki rol tek süreçte gösteriliyor. Her taraf yalnız kendi tahminini alır.")


def sahne3_fark():
    baslik("3) FARK DENEYİ | Ayşe firmanın müşterisi mi?")
    # İki ayrı senaryoda firma büyüklüğü aynı kalır. Banka kendi girdisini değiştirir.
    numaralar = [f"90555{i:07d}" for i in random.Random(42).sample(range(10**7), 61)]
    ayse, temel, digerleri, baskasi = numaralar[0], numaralar[1:31], numaralar[20:60], numaralar[60]
    for eps in (None, EPS):
        for durum, son in [("müşteri", ayse), ("müşteri değil", baskasi)]:
            firma = digerleri + [son]
            butceler = [] if eps is None else [psi.Butce(0.2, 2e-6)]
            r1, r2 = (psi.calistir(x, firma, eps, DELTA, butceler)[0] for x in (temel, temel + [ayse]))
            etiket = "DP yok" if eps is None else f"ε = {eps}"
            print(f"{etiket:7} | Ayşe {durum:13} | Ayşe'siz {r1:4}, Ayşe'li {r2:4}, fark {r2 - r1:+d}")
    print("Kesin sayımda fark üyeliği verir. Gürültülü iki sayımın farkı rastgeledir.")
    print("Her senaryo bağımsızdır. DP kolunda iki yanıt toplam ε = 0.2 ve δ = 2e-6 harcar.")


def basari(eps, tekrar):
    """Eşit öncül, bilinen taban sayı ve bağımsız yanıtlarla çoğunluk oyu.

    Komşu sayımlar c ve c+1. Simetriden tek oyun doğruluğu P(Z >= 0).
    Kesilmiş dağılımın ağırlıkları kullanılır. Beraberlikte yazı tura atılır.
    """
    if type(tekrar) is not int or tekrar < 1:
        raise ValueError("Tekrar sayısı pozitif bir tam sayı olmalı")
    g = psi.Gurultu(eps, DELTA)
    p = sum(g.agirlik[g.t:]) / sum(g.agirlik)
    return math.fsum(
        math.comb(tekrar, k) * p**k * (1 - p)**(tekrar - k) * (0.5 if 2 * k == tekrar else 1)
        for k in range((tekrar + 1) // 2, tekrar + 1)
    )


def simulasyon(eps, tekrar, deneme=20000):
    """Sadece gürültülü sayımın tekrarlı simülasyonu. Gerçek PSI sorgusu yapmaz."""
    rnd = random.Random(f"deney-2026-{eps}-{tekrar}")
    g = psi.Gurultu(eps, DELTA)
    dogru = 0
    for _ in range(deneme):
        gercek = rnd.randint(0, 1)
        z = rnd.choices(range(-g.t, g.t + 1), g.agirlik, k=tekrar)
        oy = sum(1 if gercek + x >= 1 else -1 for x in z)
        dogru += (oy > 0 if oy else rnd.random() < 0.5) == gercek
    return dogru / deneme


def sahne4_tekrar():
    baslik("4) TEKRAR | Bütçe uygulanmazsa çoğunluk oyunun başarı oranı")
    print("İki olasılık eşit, diğer kayıtlar biliniyor. Her hücre için 20.000 deneme.")
    print("tekrar      " + "".join(f"{t:>22}" for t in TEKRARLAR))
    print("DP yok      " + "".join(f"{'%100':>22}" for _ in TEKRARLAR))
    for eps in EPSILONLAR:
        hucreler = [f"%{100 * basari(eps, t):.1f} (sim %{100 * simulasyon(eps, t):.1f})"
                    for t in TEKRARLAR]
        print(f"ε = {eps:<8}" + "".join(f"{hucre:>22}" for hucre in hucreler))
    print("\nAyrı bütçe deneyi | Her taraf için toplam ε = 0.5 ve δ = 5e-6")
    butceler = [psi.Butce(0.5, 5e-6), psi.Butce(0.5, 5e-6)]
    for i in range(1, 7):
        try:
            psi.calistir(["905550000001"], ["905550000001"], EPS, DELTA, butceler)
            print(f"  Sorgu {i} yanıtlandı. Kalan ε = {butceler[0].kalan:.1f}, δ = {butceler[0].kalan_delta:g}")
        except PermissionError as hata:
            print(f"  Sorgu {i} REDDEDİLDİ. {hata}.")


def grafikler():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    renkler = ["#185DAA", "#C7541A", "#00826F"]
    koyu, gri = "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": koyu, "axes.labelcolor": gri,
                         "xtick.color": gri, "ytick.color": gri, "axes.edgecolor": "#c3c2b7",
                         "axes.spines.top": False, "axes.spines.right": False})

    g = psi.Gurultu(EPS, DELTA)
    top = sum(g.agirlik)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for gercek, renk, ad in zip((240, 241), renkler, ("Ayşe müşteri değil (sayı 240)", "Ayşe müşteri (sayı 241)")):
        ax.plot([gercek + z for z in range(-g.t, g.t + 1)], [100 * w / top for w in g.agirlik], color=renk, lw=2, ls="--" if gercek == 241 else "-", label=ad)
    ax.set(xlim=(190, 291), ylim=(0, 5.6), xlabel="Bankanın gördüğü sonuç", ylabel="Olasılık (%)")
    ax.grid(axis="y", color="#e1e0d9", lw=0.7)
    ax.legend(framealpha=1, edgecolor="none", loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig("grafik_dagilim.png", dpi=200)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    tekrarlar = range(1, 102, 2)
    for eps, renk in zip(EPSILONLAR, renkler):
        ax.plot(tekrarlar, [100 * basari(eps, t) for t in tekrarlar], color=renk, lw=2, label=f"ε = {eps}".replace(".", ","))
    ax.axhline(50, color=gri, lw=1, ls=":")
    ax.text(101, 50.8, "yazı tura (%50)", color=gri, ha="right", fontsize=9)
    ax.axvline(5, color=gri, lw=1, ls="--")
    ax.text(7, 65, "bütçe sınırı\n(ε = 0,1 için 5 sorgu)", color=gri, fontsize=8, va="center")
    ax.set(xlim=(0, 102), ylim=(48, 101), xlabel="Aynı sorunun tekrar sayısı", ylabel="Çoğunluk oyunun başarısı (%)")
    ax.grid(axis="y", color="#e1e0d9", lw=0.7)
    ax.legend(frameon=False, loc="center right", fontsize=9)
    fig.tight_layout()
    fig.savefig("grafik_tekrar.png", dpi=200)
    plt.close(fig)
    print("\nGrafikler: grafik_dagilim.png, grafik_tekrar.png")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("Eğitim demosu • Tüm veriler sentetiktir. Senaryolar birbirinden bağımsızdır.")
    banka, firma = veri_uret()
    sahne1_hash(banka, firma)
    sahne2_psi(banka, firma)
    sahne3_fark()
    sahne4_tekrar()
    try:
        grafikler()
    except ImportError:
        print("\nmatplotlib kurulu değil, grafikler atlandı.")
