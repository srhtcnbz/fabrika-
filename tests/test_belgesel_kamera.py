import shutil
import subprocess
from pathlib import Path

import pytest
from fabrika import belgesel, shots


def test_visual_continuity_and_timing():
    scenes = [dict(type=t, prompt="Wide portrait", dur=6, stock="winter forest")
              for t in ["hook", "illus", "illus", "illus", "outro"]]
    scenes[1]["gecmis"] = True
    spec = dict(scenes=scenes, brand_id="tema_belgesel", visual_anchor="1911, indigo wool")
    belgesel.prepare_visuals(spec)
    assert "cine_path" not in scenes[0]
    assert belgesel.visual_prompt(spec, scenes[1]) == "Wide portrait"
    spec["story_locked"] = True
    belgesel.prepare_visuals(spec)
    belgesel.prepare_visuals(spec)
    assert [s["cine_path"] for s in scenes] == ["push", "track", "rise", "push", "reveal"]
    assert "stock" not in scenes[1] and "stock" in scenes[2]
    assert all(belgesel.visual_prompt(spec, s).count("1911, indigo wool") == 1 for s in scenes)
    assert shots.split_long(spec) == 0 and sum(s["dur"] for s in spec["scenes"]) == 30


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js gerekli")
def test_real_camera_paths():
    html = (Path(__file__).parents[1] / "fabrika/engine.html").read_text()
    camera = html[html.index("function cineCamera"):html.index("function cineShot")]
    subprocess.run(["node", "-e", """
    const W=1080,H=1920,clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
    const esin=x=>.5-.5*Math.cos(Math.PI*clamp(x)), assert=require('assert');
    """ + camera + """
    for(const [iw,ih] of [[1080,1920],[1920,1080],[768,1344],[512,512]]) {
      for(const cine_path of ['push','track','rise','drift','reveal']) {
        for(const frames of [null,['frame']]) {
          const at=u=>cineCamera({cine_path,dur:6,frames},u,iw,ih);
          for(let i=0;i<=180;i++) {
            const [x,y,w,h]=at(i/30);
            assert(x<=0 && y<=0 && x+w>=W && y+h>=H);
            if(i) assert(at(i/30).every((v,k)=>Math.abs(v-at((i-1)/30)[k])<6));
          }
          assert.deepStrictEqual(at(6),at(7));
          const a=at(0), b=at(6);
          if(cine_path==='rise') assert(b[1]+b[3]/2>a[1]+a[3]/2);
          if(cine_path==='push') assert(b[2]>a[2]);
          if(cine_path==='reveal') assert(b[2]<a[2]);
          if(cine_path==='track') assert(b[0]+b[2]/2<a[0]+a[2]/2);
          if(cine_path==='drift') assert(b[0]+b[2]/2>a[0]+a[2]/2);
        }
      }
    }
    """], check=True)


def test_kanca_gorseli_daha_belirgin_yaklasir():
    html = (Path(__file__).parents[1] / "fabrika/engine.html").read_text(encoding="utf-8")
    assert "(sc.type === 'hook' ? 1.8 : 1)" in html and "sc.type === 'hook' ? .16 : .09" in html
