"""24 Ara: sinema videolarında konuşma bitince sahne senaryodaki süreyi beklemez (hook'ta 0,6 sn, ortada 1 sn nefes)."""
import subprocess
import imageio_ffmpeg
from fabrika import tts


def _wav(tmp_path, sn=12):
    p = str(tmp_path / "full.wav")
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "sine=f=300:r=24000", "-t", str(sn), p], check=True)
    return p


def _kos(tmp_path, brand, sil):
    spec = {"brand_id": brand, "scenes": [
        dict(type="hook", dur=4, say="a b"), dict(type="illus", dur=5, say="c d"), dict(type="outro", dur=4, say="e f")]}
    tts._SIL[0] = sil
    wt = [(0.1, 1, "a"), (1, 2.0, "b"), (2.9, 4, "c"), (4, 6.0, "d"), (7, 8, "e"), (8, 9.5, "f")]
    out = tts._assemble(spec, ["a b", "c d", "e f"], _wav(tmp_path), {0: 2.4, 1: 6.5}, str(tmp_path), wt)
    return spec["scenes"], tts._duration(out)


def test_sinemada_olu_hava_kesilir(tmp_path):
    sc, ses = _kos(tmp_path, "tema_belgesel", [(2.0, 2.9), (6.0, 7.0)])
    assert sc[0]["dur"] == 2.6 and sc[1]["dur"] == 4.6      # 2,0 + 0,6 · (6,0 - 2,4) + 1,0
    assert abs(ses - sum(s["dur"] for s in sc)) < .1        # ses ile görüntü aynı boyda
    assert all(w[1] <= s["dur"] for s in sc for w in s["words"])


def test_sessizlik_olculemezse_konusma_kesilmez(tmp_path):
    sc, _ = _kos(tmp_path, "tema_belgesel", [])
    assert sc[0]["dur"] == 3.0                              # kesim 2,4 + 0,6: sesin hiçbir parçası atılmaz


def test_sinir_kelimeden_cumle_ici_nefese_degil():
    wt = [(0, .5, "Tünellere"), (.6, 1, "durmadan"), (1.1, 1.3, "su"), (1.8, 2.3, "sızıyor."), (3.1, 3.6, "Pompalar"), (3.7, 4, "susarsa.")]
    sil = [(1.35, 1.75), (2.35, 3.05)]                      # ilki cümle içi nefes
    cuts = tts._cuts_from_words(["Tünellere durmadan su sızıyor.", "Pompalar susarsa."], wt, sil)
    assert abs(cuts[0] - 2.7) < 1e-6
    assert abs(tts._cuts_from_words(["Tünellere durmadan su sızıyor.", "Pompalar susarsa."], wt, [])[0] - 2.7) < 1e-6
    assert tts._cuts_from_words(["tek", "iki"], wt, sil) is None


def test_diger_temalar_degismez(tmp_path):
    sc, _ = _kos(tmp_path, "hat_atolyesi", [(2.0, 2.9), (6.0, 7.0)])
    assert sc[0]["dur"] == 4 and sc[1]["dur"] == 5
