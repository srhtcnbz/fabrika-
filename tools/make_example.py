"""Örnek sahne spec'i üretir (fabrika/example_spec.json). Claude'a few-shot örnek olarak da verilir."""
import json

def rail(cx):
    return {"k": "poly", "c": "white", "fill": "solid", "w": 3, "pts": [[cx-50,480],[cx-50,468],[cx-9,462],[cx-9,430],[cx-35,424],[cx-35,404],[cx+35,404],[cx+35,424],[cx+9,430],[cx+9,462],[cx+50,468],[cx+50,480]]}

def base(instant):
    t = {"at": 0, "dur": .01} if instant else {}
    els = [
        {"k": "rect", "x": 0, "y": 700, "w": 900, "h": 170, "c": "muted", "fill": "dots", **({"at":0,"dur":.01} if instant else {"at":0,"dur":.8})},
        {"k": "poly", "c": "cyan", "fill": "stones", "pts": [[250,520],[650,520],[820,700],[80,700]], **({"at":0,"dur":.01} if instant else {"at":.5,"dur":1.0})},
        {"k": "rect", "x": 230, "y": 480, "w": 440, "h": 40, "c": "white", "fill": "hatch", **({"at":0,"dur":.01} if instant else {"at":1.1,"dur":.6})},
        {**rail(330), **({"at":0,"dur":.01} if instant else {"at":1.5,"dur":.6})},
        {**rail(570), **({"at":0,"dur":.01} if instant else {"at":1.7,"dur":.6})},
    ]
    return els

def labels(at0):
    return [
        {"k": "label", "x": 450, "y": 370, "text": "ray", "a": "c", "c": "white", "at": at0},
        {"k": "label", "x": 690, "y": 500, "text": "travers", "a": "l", "c": "white", "at": at0 + .25},
        {"k": "label", "x": 450, "y": 610, "text": "balast", "a": "c", "c": "amber", "box": True, "at": at0 + .5},
        {"k": "label", "x": 450, "y": 790, "text": "zemin", "a": "c", "c": "muted", "at": at0 + .75},
    ]

spec = {"brand_id": "hat_atolyesi", "scenes": [
    {"type": "hook", "dur": 3.4, "lines": ["Rayların altındaki", "*taşlar* neden", "orada?"], "sub": "ÇİZİM NO. 001 · BALAST",
     "say": "Rayların altındaki taşlar neden orada?"},
    {"type": "diagram", "dur": 4.2, "caption": ["*Balast*: rayın altındaki", "kırma taş yatağı"],
     "elements": base(False) + labels(2.3), "say": "Bu taş yatağına balast denir."},
    {"type": "diagram", "dur": 4.8, "caption": ["Tren yükü *yayılıyor*,", "zemin ezilmiyor"],
     "elements": base(True) + [
        {"k": "arrow", "x1": 330, "y1": 270, "x2": 330, "y2": 395, "c": "red", "w": 9, "at": .2},
        {"k": "arrow", "x1": 570, "y1": 270, "x2": 570, "y2": 395, "c": "red", "w": 9, "at": .3},
        {"k": "label", "x": 450, "y": 235, "text": "tren yükü", "a": "c", "c": "red", "box": True, "at": .4}] + [
        {"k": "arrow", "x1": 300 + i * 50, "y1": 530, "x2": 450 + (i - 3) * 125, "y2": 840, "c": "amber", "w": 6, "at": 1.0 + i * .12} for i in range(7)] + [
        {"k": "line", "x1": 250, "y1": 520, "x2": 40, "y2": 860, "c": "amber", "dash": True, "w": 3, "at": 2.0},
        {"k": "line", "x1": 650, "y1": 520, "x2": 860, "y2": 860, "c": "amber", "dash": True, "w": 3, "at": 2.0},
        {"k": "dim", "x1": 40, "y1": 915, "x2": 860, "y2": 915, "text": "yük geniş alana yayılır", "c": "amber", "at": 2.4}],
     "say": "Trenin ağırlığını geniş bir alana yayar, zemin ezilmez."},
    {"type": "diagram", "dur": 4.2, "caption": ["Suyu *süzer*,", "rayın altında bekletmez"],
     "elements": base(True) + [
        {"k": "arrow", "x1": 300 + i * 100, "y1": 540, "x2": 300 + i * 100, "y2": 690, "c": "blue", "w": 6, "at": .3 + i * .15} for i in range(4)] + [
        {"k": "arrow", "x1": 440, "y1": 740, "x2": 70, "y2": 740, "c": "blue", "w": 7, "at": 1.2},
        {"k": "arrow", "x1": 460, "y1": 740, "x2": 830, "y2": 740, "c": "blue", "w": 7, "at": 1.2},
        {"k": "label", "x": 450, "y": 820, "text": "su dışarı akar", "a": "c", "c": "blue", "box": True, "at": 1.6}],
     "say": "Yağmur suyunu aralarından süzüp raydan uzaklaştırır."},
    {"type": "compare", "dur": 4.6, "caption": ["Köşeli taşlar *kenetlenir*"],
     "left": {"title": "Yuvarlak taş", "tone": "bad", "items": ["Kayar", "Yük altında yer değiştirir"]},
     "right": {"title": "Köşeli taş", "tone": "good", "items": ["Birbirine kenetlenir", "Rayı yerinde tutar"]},
     "say": "Köşeli taşlar birbirine kenetlenir ve rayı yerinde tutar."},
    {"type": "outro", "dur": 3.4, "text": "Sıradaki mühendislik sırrı için takip et.", "say": "Sıradaki konu için takip et."},
]}
json.dump(spec, open("fabrika/example_spec.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("scenes:", len(spec["scenes"]), "toplam sn:", sum(s["dur"] for s in spec["scenes"]))
