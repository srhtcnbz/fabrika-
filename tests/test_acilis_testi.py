"""Açılış A/B testi (19 Ara): belgesel videolar sırayla hızlı / sakin açılır; motor yalnız ilk çekimi ilk 0,7 sn'de yakından açar."""
import shutil
import subprocess
from pathlib import Path

import pytest
from fabrika import belgesel
from fabrika.analytics import breakdown_lines, opening


def test_arms_alternate_only_for_documentary_with_test_on():
    ch = {"acilis_test": True}
    assert [belgesel.opening_mode(ch, n, True) for n in range(5)] == ["hizli", "sakin", "hizli", "sakin", "hizli"]
    assert belgesel.opening_mode(ch, 0, False) is None                    # haber / fragman: belgesel değil
    assert belgesel.opening_mode({}, 0, True) is None                     # İngilizce kanalda test yok
    assert belgesel.opening_mode({"acilis_test": False}, 0, True) is None


def test_fixed_arm_overrides_alternation():
    ch = {"acilis": "hizli", "acilis_test": False}                         # 27 Ara: test bitti, Türkçe kanal hep hızlı
    assert [belgesel.opening_mode(ch, n, True) for n in range(4)] == ["hizli"] * 4
    assert belgesel.opening_mode({"acilis": "sakin", "acilis_test": True}, 0, True) == "sakin"   # sabit kol testten önce gelir
    assert belgesel.opening_mode(ch, 0, False) is None                    # haber / fragman yine dışarıda
    assert belgesel.opening_mode({"acilis": "baska", "acilis_test": True}, 1, True) == "sakin"   # tanınmayan değer yok sayılır


def test_turkish_channel_is_fixed_fast_and_english_untouched():
    from fabrika.main import load_channels
    tr, en = load_channels()[0], [c for c in load_channels() if c["id"] == "promptlab_en"][0]
    assert tr["id"] == "demiryolu_tr" and belgesel.opening_mode(tr, 1, True) == "hizli"
    assert belgesel.opening_mode(en, 0, True) is None


def test_flag_goes_only_to_first_shot_of_cinema_spec():
    spec = dict(brand_id="tema_belgesel", scenes=[dict(type="hook"), dict(type="illus", acilis="hizli"), dict(type="outro")])
    assert belgesel.apply_opening(spec, "hizli")
    assert [s.get("acilis") for s in spec["scenes"]] == ["hizli", None, None]
    assert not belgesel.apply_opening(spec, "sakin") and not any("acilis" in s for s in spec["scenes"])
    assert not belgesel.apply_opening(spec, None)
    other = dict(brand_id="tema_poster", scenes=[dict(type="hook")])
    assert not belgesel.apply_opening(other, "hizli") and "acilis" not in other["scenes"][0]   # sinema dışı markada motor bu alanı okumaz
    assert not belgesel.apply_opening({}, "hizli") and not belgesel.apply_opening(None, "hizli")


def v(views, arm, age=100, engaged=None):
    p = dict(title="t", views=views, age_h=age, pub_h=16, belgesel=True, source="fabrika", acilis=arm)
    if engaged is not None:
        p["engaged_pct"] = engaged
    return p


def test_report_line_needs_three_mature_videos_per_arm():
    rows = [v(1000, "hizli", engaged=36), v(900, "hizli", engaged=30), v(4, "hizli", engaged=100),
            v(300, "sakin", engaged=24), v(950, "sakin", engaged=26), v(200, "sakin"),
            v(9999, "sakin", age=20), v(500, None)]                        # genç video ve test öncesi video girmez
    perf = {i: p for i, p in enumerate(rows)}
    assert opening(perf) == {"hizli": dict(n=3, median=900, dead=1, seed=2, engaged=33.0),
                             "sakin": dict(n=3, median=300, dead=0, seed=1, engaged=25.0)}
    line = breakdown_lines(perf)[-1]
    assert line.startswith("🎬 Açılış testi") and "hızlı: 3 video, medyan 900" in line and "sakin: 3 video" in line and "geçilmeyen %33.0" in line
    assert opening({i: p for i, p in enumerate(rows[:5])}) == {}           # sakin kolda 2 video: erken hüküm yok
    assert opening({0: v(100, "hizli")}) == {} and opening(None) == {}
    assert not any("Açılış" in x for x in breakdown_lines({i: v(100, None) for i in range(6)}))


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js gerekli")
def test_engine_opening_push_settles_into_normal_path():
    html = (Path(__file__).parents[1] / "fabrika/engine.html").read_text(encoding="utf-8")
    camera = html[html.index("function cineCamera"):html.index("function cineShot")]
    shot = html[html.index("function cineShot"):html.index("function sCine")]
    assert "function cineOpen" in camera and shot.count("cineOpen(sc, u)") == 1      # yolsuz (İngilizce) çekim dalı da aynı itmeyi kullanır
    subprocess.run(["node", "-e", """
    const W=1080,H=1920,clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
    const esin=x=>.5-.5*Math.cos(Math.PI*clamp(x)), assert=require('assert');
    """ + camera + """
    for(const [iw,ih] of [[864,1536],[1080,1920],[1920,1080]]) for(const frames of [null,['f']]) for(const cine_path of ['push','track']) {
      const calm=u=>cineCamera({cine_path,dur:4,frames},u,iw,ih), fast=u=>cineCamera({cine_path,dur:4,frames,acilis:'hizli'},u,iw,ih);
      assert(fast(0)[2] > calm(0)[2]*1.15);                                  // t=0: belirgin yakın plan
      for(let i=0;i<=150;i++) { const [x,y,w,h]=fast(i/30); assert(x<=0 && y<=0 && x+w>=W && y+h>=H); }   // kare hep dolu
      for(let i=1;i<=21;i++) assert(fast(i/30)[2]-calm(i/30)[2] < fast((i-1)/30)[2]-calm((i-1)/30)[2]);    // fark her karede kapanır
      for(const u of [.7,.71,1,4,4.5]) assert.deepStrictEqual(fast(u),calm(u));                            // 0,7 sn'den sonra sakin yolun aynısı (geçişte zıplama yok)
      assert(fast(.7-1/30)[2]-calm(.7-1/30)[2] < 1);                         // oturuş yumuşak: son karede fark 1 pikselin altında
    }
    assert.strictEqual(cineOpen({},0),0); assert.strictEqual(cineOpen({acilis:'sakin'},0),0);
    """], check=True)
