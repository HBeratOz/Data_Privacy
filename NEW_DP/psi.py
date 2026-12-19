"""DDH tabanlı PSI-Cardinality + Differential Privacy.

Banka ve e-ticaret firması ortak tekil telefon numarası sayısını tahmin eder.
Her tarafın sonucunda diğer tarafın bağımsız gürültüsü bulunur. Gürültü sıfır
da olabilir. İki rolü tek süreçte oynatan simülatör güven sınırı oluşturmaz.

Eğitim amaçlıdır; gerçek müşteri verisiyle kullanılmamalıdır.
"""
from bisect import bisect_right
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import accumulate
import hashlib
import math
import re
import secrets
from threading import Lock

# RFC 3526, grup 14: 2048 bitlik güvenli asal (P = 2Q + 1, Q da asal).
P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74"
    "020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F1437"
    "4FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF05"
    "98DA48361C55D39A69163FA8FD24CF5F83655D23DCA3AD961C62F356208552BB"
    "9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF695581718"
    "3995497CEA956AE515D2261898FA051015728E5A8AACAA68FFFFFFFFFFFFFFFF",
    16,
)
_rng = secrets.SystemRandom()
_butce_kilidi = Lock()


def normalize(numara):
    """Türkiye cep telefonu yazımlarını '905321234567' biçimine getirir."""
    if not isinstance(numara, str):
        raise ValueError("Cep telefonu metin olmalı")
    rakamlar = re.sub(r"[\s().-]", "", numara)
    if not re.fullmatch(r"(0090|\+?90|0)?5[0-9]{9}", rakamlar):
        raise ValueError("Geçersiz cep telefonu biçimi")
    return "90" + rakamlar[-10:]


def gruba_hashle(metin):
    """Metni, P modunda karesel kalanlar altgrubunun bir elemanına eşler."""
    # 2304 bit üretip P'ye indirgemek dağılımı düzgüne yaklaştırır; kare almak altgruba taşır.
    h = b"".join(hashlib.sha256(bytes([i]) + metin.encode()).digest() for i in range(9))
    return pow(int.from_bytes(h, "big"), 2, P)


def yeni_anahtar():
    # Eğitim demosunda hız için 256 bitlik kısa üs kullanılır.
    return secrets.randbits(256) | (1 << 255)


def maskele(elemanlar, anahtar):
    sonuc = [pow(x, anahtar, P) for x in elemanlar]
    _rng.shuffle(sonuc)  # sıra bilgisi kimin eşleştiğini ele verirdi
    return sonuc


def _sayi(deger):
    """Kullanıcının ondalık olarak verdiği bütçeyi yuvarlamadan tut."""
    if type(deger) not in (int, float) or (type(deger) is float and not math.isfinite(deger)):
        raise ValueError("Sonlu bir sayı gerekli")
    return Fraction(str(deger))


class Gurultu:
    """[-t, t] aralığına kesilmiş iki yönlü geometrik (ayrık Laplace) gürültü.

    Komşu kümeler aynı büyüklükte ve tek bir numara farklıdır.
    Sayımın duyarlılığı 1'dir. epsilon=None yalnızca gürültüsüz karşılaştırmadır.
    """

    def __init__(self, epsilon, delta=1e-6):
        self.epsilon, self.t, self.delta = epsilon, 0, 1.0
        if epsilon is None:
            return
        hedef = _sayi(delta)
        if _sayi(epsilon) <= 0 or not 0 < hedef < 1:
            raise ValueError("epsilon > 0 ve 0 < delta < 1 olmalı")

        # Merkezden dışarıya doğru tam sayı ağırlıkları üret. Yukarı yuvarlamak
        # komşu ağırlıkların oranını exp(epsilon) sınırının içinde tutar.
        with localcontext() as ctx:
            ctx.prec = 40
            oran = (-Decimal(str(epsilon))).exp().next_plus()
            pay, payda = min(Decimal(1), max(oran, Decimal("1e-32"))).as_integer_ratio()
        yarim = [10**32]
        toplam = yarim[0]
        # Sayım bir kayınca tek bir uç açıkta kalır. Her adımda yalnızca
        # iki yeni uç eklenir. Çok büyük kukla listelerini demoda reddet.
        for t in range(1, 10001):
            uc = (yarim[-1] * pay + payda - 1) // payda
            yarim.append(uc)
            toplam += 2 * uc
            if uc * hedef.denominator <= toplam * hedef.numerator:
                self.t, self.delta = t, uc / toplam
                break
        else:
            raise ValueError("Bu parametreler demo sınırını aşıyor (t > 10000)")
        self.agirlik = yarim[:0:-1] + yarim
        self._birikimli = list(accumulate(self.agirlik))

    def ornekle(self):
        if self.epsilon is None:
            return 0
        cekilis = secrets.randbelow(self._birikimli[-1])
        return bisect_right(self._birikimli, cekilis) - self.t


class Butce:
    """Aynı veri için sorgular arasında yeniden kullanılacak bellek içi bütçe.

    Her yanıtta istenen ε ve δ üst sınırları birlikte düşülür.
    """

    def __init__(self, toplam, toplam_delta=5e-6):
        self._kalan = _sayi(toplam)
        self._kalan_delta = _sayi(toplam_delta)
        if self._kalan < 0 or not 0 <= self._kalan_delta < 1:
            raise ValueError("Toplam epsilon ≥ 0 ve 0 ≤ toplam delta < 1 olmalı")

    @property
    def kalan(self):
        return float(self._kalan)

    @property
    def kalan_delta(self):
        return float(self._kalan_delta)

    def harca(self, epsilon, delta=1e-6):
        _butcelerden_dus((self,), epsilon, delta)


def _butcelerden_dus(butceler, epsilon, delta):
    e, d = _sayi(epsilon), _sayi(delta)
    if e <= 0 or not 0 < d < 1:
        raise ValueError("Geçersiz sorgu maliyeti")
    if not butceler or not all(isinstance(b, Butce) for b in butceler):
        raise ValueError("DP için en az bir geçerli bütçe gerekli")
    if len(set(butceler)) != len(butceler):
        raise ValueError("Aynı bütçe bir sorguda iki kez verilemez")
    # İki tarafın onayını birlikte al. Reddedilen sorgu kimseye yazılmaz.
    with _butce_kilidi:
        for b in butceler:
            if e > b._kalan or d > b._kalan_delta:
                raise PermissionError("Gizlilik bütçesi yetersiz")
        for b in butceler:
            b._kalan -= e
            b._kalan_delta -= d


class Banka:
    def __init__(self, telefonlar, gurultu):
        self.kume = {normalize(x) for x in telefonlar}
        self.gurultu = gurultu
        self.anahtar = yeni_anahtar()  # her oturum için yeni anahtar

    def adim1(self):
        """Banka -> Firma: {H(x)^a} (müşteriler + herkesin bildiği 2t kukla)."""
        kuklalar = [f"kukla|{i}" for i in range(2 * self.gurultu.t)]
        return maskele([gruba_hashle("tel|" + x) for x in self.kume] + list(map(gruba_hashle, kuklalar)),
                       self.anahtar)

    def adim3(self, cift_maskeli, firma_maskeli):
        """Banka sayar. Gördüğü: kesişim + firmanın gürültüsü."""
        ortak = set(cift_maskeli) & {pow(y, self.anahtar, P) for y in firma_maskeli}
        self.sonuc = len(ortak) - self.gurultu.t
        return self.sonuc

    def adim4(self):
        """Banka -> Firma: kendi sonucu + bankanın gürültüsü."""
        return self.sonuc + self.gurultu.ornekle()


class Firma:
    def __init__(self, telefonlar, gurultu):
        self.kume = {normalize(x) for x in telefonlar}
        self.gurultu = gurultu
        self.anahtar = yeni_anahtar()

    def adim2(self, banka_maskeli):
        """Firma -> Banka: {H(x)^ab} karışık ve {H(y)^b} karışık.

        Firma gürültüsünü, kuklalardan gizli sayıda (t+z) tanesini kendi listesine koyarak ekler.
        Kalan yeri rastgele dolguyla tamamlar; yoksa listenin uzunluğu z'yi ele verirdi.
        """
        t = self.gurultu.t
        self.z = self.gurultu.ornekle()
        k = t + self.z
        kuklalar = [f"kukla|{i}" for i in range(k)]
        dolgular = ["dolgu|" + secrets.token_hex(32) for _ in range(2 * t - k)]
        kendi = [gruba_hashle(x) for x in ["tel|" + y for y in self.kume] + kuklalar + dolgular]
        return maskele(banka_maskeli, self.anahtar), maskele(kendi, self.anahtar)

    def adim5(self, banka_mesaji):
        """Firma kendi gürültüsünü çıkarır. Kalan: kesişim + bankanın gürültüsü."""
        self.sonuc = banka_mesaji - self.z
        return self.sonuc


def calistir(banka_listesi, firma_listesi, epsilon, delta=1e-6, butceler=()):
    """Yalnızca simülatör için (banka sonucu, firma sonucu, liste uzunlukları).

    DP sorgularında aynı bütçe nesnelerini tekrar kullanın. Gürültüsüz deney
    için açıkça epsilon=None verin. Taraflara yalnız kendi sonucu iletilir.
    """
    butceler = tuple(butceler)
    g = Gurultu(epsilon, delta)
    banka, firma = Banka(banka_listesi, g), Firma(firma_listesi, g)
    if epsilon is not None:
        _butcelerden_dus(butceler, epsilon, delta)
    elif butceler:
        raise ValueError("Bütçeli sorgu gürültüsüz çalıştırılamaz")
    m1 = banka.adim1()
    m2, m3 = firma.adim2(m1)
    banka.adim3(m2, m3)
    m4 = banka.adim4()
    firma.adim5(m4)
    # m4 ve iki sonuç birlikte tam sayımı açığa çıkarır. Ham mesajları kaydetme.
    return banka.sonuc, firma.sonuc, (len(m1), len(m2), len(m3))
