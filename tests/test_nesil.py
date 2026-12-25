"""25 Ara: önceki ve yeni üretim yöntemi raporda ayrı; ikizler ve genç videolar sayılmaz."""
import inspect
from fabrika import analytics as A, main


def _p(v, yeni=False, hook=None, age=60, fmt="belgesel"):
    return dict(title="t", views=v, age_h=age, belgesel=True, source="fabrika", pub_h=13, format=fmt, nesil=A.NESIL if yeni else None, hook_real=hook)


def test_gruplar():
    r = [_p(v) for v in (10, 100, 300)] + [_p(v, True, True) for v in (900, 1000, 1100)] + [_p(5, True, False), _p(9999, True, age=20), _p(9999, True, fmt="ikiz"), _p(8888, age=400)]
    g = A.nesil_groups(dict(enumerate(r)))
    assert list(g) == ["önceki yöntem", "yeni yöntem", "yeni, ilk kare gerçek"]
    assert g["önceki yöntem"]["median"] == 100 and g["yeni yöntem"]["n"] == 4 and g["yeni, ilk kare gerçek"]["median"] == 1000
    assert "🆕 Yöntem" in A.breakdown_lines(dict(enumerate(r)))[-1]
    assert A.nesil_groups(dict(enumerate(r[:3]))) == {} and A.nesil_groups(None) == {}


def test_kuyruga_yazilir():
    src = inspect.getsource(main.generate)
    assert src.index('item["nesil"], item["hook_real"]') < src.index("q.append(item)")


def test_yayinda_yeni_yontem_once():
    q = [dict(id="eski"), dict(id="v", vitrin=True), dict(id="yeni1", nesil=A.NESIL), dict(id="yeni2", nesil=A.NESIL)]
    assert [i["id"] for i in main.yayin_sirasi(q)] == ["v", "yeni1", "yeni2", "eski"]
    assert q[0]["id"] == "eski" and "in yayin_sirasi(q)" in inspect.getsource(main.publish)


def test_dusuk_puanli_konu_bir_kez_daha_denenir():
    q = [dict(channel="a", title="Metro", low=True, status="pending"), dict(channel="a", title="Buz", status="published"), dict(channel="b", title="X")]
    assert main.yapilan_basliklar(q, "a") == ["Buz"]
    q.append(dict(channel="a", title="Metro", low=True, status="pending"))
    assert main.yapilan_basliklar(q, "a") == ["Metro", "Buz", "Metro"]
    q[-1] = dict(channel="a", title="Metro", status="published")
    assert "Metro" in main.yapilan_basliklar(q, "a")
