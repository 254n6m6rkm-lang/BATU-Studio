"""Apply v18 Studio UI and full offline build changes to the verified v17 archive."""
from pathlib import Path
import shutil
import sys
import ast

ROOT=Path(sys.argv[1]).resolve()
SRC=ROOT/"source"

def replace(text, old, new):
    if old not in text: raise RuntimeError("Missing patch anchor: "+old[:100])
    return text.replace(old,new,1)

def write(path, content):
    if path.suffix==".py": ast.parse(content)
    path.write_text(content,encoding="utf-8")

app=SRC/"app.py"
s=app.read_text(encoding="utf-8")
s=replace(s,'APP_VERSION = "v17.0"','APP_VERSION = "v18.0"\nVOCAL_ENGINE = ROOT / "vocal" / "BatuVocal.exe"')
s=replace(s,'ctk.set_default_color_theme("blue")','''ctk.set_default_color_theme("blue")
# Consistent studio design tokens for all existing controls.
for widget, colors in {
    "CTk": {"fg_color":["#0b1019","#0b1019"]},
    "CTkFrame":{"fg_color":["#151e2c","#151e2c"],"top_fg_color":["#1b2636","#1b2636"],"border_color":["#253348","#253348"]},
    "CTkButton":{"fg_color":["#176b6b","#176b6b"],"hover_color":["#218b88","#218b88"],"text_color":["#f0fcff","#f0fcff"],"corner_radius":9},
    "CTkEntry":{"fg_color":["#0e1623","#0e1623"],"border_color":["#34435a","#34435a"],"text_color":["#e8effa","#e8effa"],"corner_radius":9},
    "CTkTextbox":{"fg_color":["#0e1623","#0e1623"],"border_color":["#34435a","#34435a"],"text_color":["#e8effa","#e8effa"],"corner_radius":9},
    "CTkOptionMenu":{"fg_color":["#23334a","#23334a"],"button_color":["#2a4157","#2a4157"],"button_hover_color":["#36536d","#36536d"],"text_color":["#e8effa","#e8effa"]},
    "CTkProgressBar":{"fg_color":["#26364c","#26364c"],"progress_color":["#2dd4bf","#2dd4bf"]},
    "CTkCheckBox":{"fg_color":["#176b6b","#176b6b"],"hover_color":["#218b88","#218b88"]},
    "CTkLabel":{"text_color":["#e8effa","#e8effa"]},
}.items():
    ctk.ThemeManager.theme[widget].update(colors)


class StudioPages(ctk.CTkFrame):
    """Navigation with a stable tab-compatible API for existing browser transfer logic."""
    ITEMS = [
        ("Ana Sayfa","01  Genel bakış"),
        ("İndirici","02  Medya indir"),
        ("Karaoke","03  AI Karaoke"),
        ("Ayrıştırıcı","04  Kanal ayır"),
        ("YouTube","05  YouTube"),
        ("Dönüştürücü","06  Dönüştür"),
        ("Geçmiş","07  Arşiv"),
        ("Kayıtlar","08  Sistem kayıtları"),
    ]
    def __init__(self,parent):
        super().__init__(parent,fg_color="transparent")
        rail=ctk.CTkFrame(self, width=220,fg_color="#101825",corner_radius=0)
        rail.pack(side="left",fill="y",padx=(0,12)); rail.pack_propagate(False)
        ctk.CTkLabel(rail,text="STÜDYO",text_color="#8ba0b8",font=ctk.CTkFont(size=11,weight="bold")).pack(anchor="w",padx=20,pady=(22,10))
        self.buttons={}; self.pages={}
        for name,label in self.ITEMS:
            b=ctk.CTkButton(rail,text=label,anchor="w",height=43,fg_color="transparent",hover_color="#24344a",text_color="#cbd8e8",command=lambda n=name:self.set(n))
            b.pack(fill="x",padx=12,pady=4); self.buttons[name]=b
        ctk.CTkLabel(rail,text="OFFLINE AI  /  v18",text_color="#2dd4bf",font=ctk.CTkFont(size=12,weight="bold")).pack(side="bottom",pady=20)
        self.body=ctk.CTkFrame(self,fg_color="#0b1019",corner_radius=0)
        self.body.pack(side="left",fill="both",expand=True)
        self.current=None
    def add(self,name):
        self.pages[name]=ctk.CTkFrame(self.body,fg_color="#101825",corner_radius=16)
    def tab(self,name): return self.pages[name]
    def set(self,name):
        if self.current: self.pages[self.current].pack_forget()
        for key,b in self.buttons.items():
            b.configure(fg_color="#176b6b" if key==name else "transparent",text_color="#ffffff" if key==name else "#cbd8e8")
        self.pages[name].pack(fill="both",expand=True)
        self.current=name
    def get(self): return self.current
''')
s=replace(s,'self.geometry("1180x780")\n        self.minsize(1020, 700)','self.geometry("1320x820")\n        self.minsize(1180, 740)\n        self.last_vocal_outputs = {}')
begin=s.index('    def build_ui(self):')
end=s.index('    def section_title(',begin)
s=s[:begin]+'''    def build_ui(self):
        top=ctk.CTkFrame(self,corner_radius=0,fg_color="#101825",height=76)
        top.pack(fill="x")
        ctk.CTkLabel(top,text="BATU",font=ctk.CTkFont(size=30,weight="bold"),text_color="#f0fcff").pack(side="left",padx=(26,6),pady=18)
        ctk.CTkLabel(top,text="STUDIO",font=ctk.CTkFont(size=22,weight="bold"),text_color="#2dd4bf").pack(side="left",pady=18)
        ctk.CTkLabel(top,text="PRO  /  18.0",font=ctk.CTkFont(size=12,weight="bold"),text_color="#8ba0b8").pack(side="left",padx=18)
        self.runtime_lbl=ctk.CTkLabel(top,text="Motorlar kontrol ediliyor...",text_color="#8ba0b8")
        self.runtime_lbl.pack(side="right",padx=24)
        self.tabs=StudioPages(self)
        self.tabs.pack(fill="both",expand=True,padx=12,pady=(12,12))
        for name,_ in StudioPages.ITEMS: self.tabs.add(name)
        self.build_dashboard(self.tabs.tab("Ana Sayfa"))
        self.build_downloader(self.tabs.tab("İndirici"))
        self.build_karaoke(self.tabs.tab("Karaoke"))
        self.build_separator(self.tabs.tab("Ayrıştırıcı"))
        self.build_browser(self.tabs.tab("YouTube"))
        self.build_converter(self.tabs.tab("Dönüştürücü"))
        self.build_history(self.tabs.tab("Geçmiş"))
        self.build_logs(self.tabs.tab("Kayıtlar"))
        self.tabs.set("Ana Sayfa")

    def build_dashboard(self,tab):
        hero=ctk.CTkFrame(tab,fg_color="#192b3a",corner_radius=16)
        hero.pack(fill="x",padx=24,pady=(24,18))
        ctk.CTkLabel(hero,text="BATU  /  AUDIO WORKSPACE",text_color="#2dd4bf",font=ctk.CTkFont(size=12,weight="bold")).pack(anchor="w",padx=24,pady=(22,3))
        ctk.CTkLabel(hero,text="Sahneye hazır ses.",font=ctk.CTkFont(size=36,weight="bold"),text_color="#f4f8ff").pack(anchor="w",padx=24)
        ctk.CTkLabel(hero,text="Medya, karaoke ve enstrüman kanalları tek çalışma alanında.",text_color="#b4c6d9",font=ctk.CTkFont(size=15)).pack(anchor="w",padx=24,pady=(4,14))
        ctk.CTkButton(hero,text="AI Karaoke başlat",height=42,width=200,command=lambda:self.tabs.set("Karaoke")).pack(anchor="w",padx=24,pady=(0,22))
        cards=ctk.CTkFrame(tab,fg_color="transparent"); cards.pack(fill="x",padx=24)
        cards.grid_columnconfigure((0,1),weight=1)
        for i,(tag,title,desc,dest) in enumerate([
            ("01 / HIZLI","Medya merkezi","YouTube'dan seç, indir veya dönüştür.","YouTube"),
            ("02 / AI","Vokal stüdyosu","MDX23C ve Mel-Band RoFormer seçimi.","Karaoke"),
            ("03 / STEMS","Kanal laboratuvarı","4 ve 6 kanal enstrüman ayrıştırma.","Ayrıştırıcı"),
            ("04 / ARŞİV","Çalışmalarım","Tamamlanan işlemler ve çıktı dosyaları.","Geçmiş")]):
            card=ctk.CTkFrame(cards,fg_color="#192334",corner_radius=14,border_width=1,border_color="#293b51")
            card.grid(row=i//2,column=i%2,sticky="nsew",padx=6,pady=6)
            ctk.CTkLabel(card,text=tag,text_color="#2dd4bf",font=ctk.CTkFont(size=11,weight="bold")).pack(anchor="w",padx=16,pady=(14,3))
            ctk.CTkLabel(card,text=title,font=ctk.CTkFont(size=21,weight="bold")).pack(anchor="w",padx=16)
            ctk.CTkLabel(card,text=desc,text_color="#aabed2",wraplength=310,justify="left").pack(anchor="w",padx=16,pady=(4,8))
            ctk.CTkButton(card,text="Çalışma alanını aç",height=34,fg_color="#23364a",hover_color="#315169",command=lambda n=dest:self.tabs.set(n)).pack(anchor="w",padx=16,pady=(0,15))

'''+s[end:]
s=replace(s,'size=22, weight="bold")).pack(anchor="w", padx=20, pady=(18, 2))','size=26, weight="bold")).pack(anchor="w", padx=20, pady=(20, 2))')
s=replace(s,'self.karaoke_quality = ctk.StringVar(value="Dengeli")','self.karaoke_quality = ctk.StringVar(value="Hızlı · MDX23C")\n        self.karaoke_preview = ctk.BooleanVar(value=False)')
s=replace(s,'self.option_cell(opts, 0, "AI kalitesi", self.karaoke_quality, ["Dengeli", "Yüksek"])','self.option_cell(opts, 0, "AI motoru", self.karaoke_quality, ["Hızlı · MDX23C", "Stüdyo · RoFormer", "Klasik · Demucs"])')
start=s.index('        self.karaoke_btn =')
end=s.index('    def build_separator(',start)
s=s[:start]+'''        info=ctk.CTkFrame(tab,fg_color="#192b3a",corner_radius=12)
        info.pack(fill="x",padx=20,pady=(0,12))
        ctk.CTkLabel(info,text="HIZLI  /  MDX23C    •    STÜDYO  /  RoFormer INT8",font=ctk.CTkFont(size=13,weight="bold"),text_color="#2dd4bf").pack(anchor="w",padx=15,pady=(12,3))
        ctk.CTkLabel(info,text="İki ONNX modeli yerel çalışır. Stüdyo modu daha fazla işlem gücü ister.",text_color="#b4c6d9",wraplength=740,justify="left").pack(anchor="w",padx=15,pady=(0,8))
        ctk.CTkCheckBox(info,text="15 saniyelik hızlı ön izleme oluştur",variable=self.karaoke_preview).pack(anchor="w",padx=15,pady=(0,12))
        controls=ctk.CTkFrame(tab,fg_color="transparent")
        controls.pack(fill="x",padx=20,pady=(0,12))
        self.karaoke_btn=ctk.CTkButton(controls,text="AYRIŞTIRMAYI BAŞLAT",height=44,width=210,command=self.start_karaoke,font=ctk.CTkFont(size=14,weight="bold"))
        self.karaoke_btn.pack(side="left")
        ctk.CTkButton(controls,text="Durdur",height=44,width=94,fg_color="#71343f",hover_color="#8b4050",command=self.stop_current).pack(side="left",padx=8)
        self.karaoke_status=ctk.CTkLabel(tab,text="Hazır",anchor="w",wraplength=740,justify="left")
        self.karaoke_status.pack(fill="x",padx=20,pady=(0,6))
        self.karaoke_progress=ctk.CTkProgressBar(tab,height=10)
        self.karaoke_progress.pack(fill="x",padx=20); self.karaoke_progress.set(0)
        result=ctk.CTkFrame(tab,fg_color="#192334",corner_radius=12)
        result.pack(fill="x",padx=20,pady=16)
        ctk.CTkLabel(result,text="SON ÇIKTI",text_color="#8ba0b8",font=ctk.CTkFont(size=11,weight="bold")).pack(anchor="w",padx=14,pady=(10,5))
        row=ctk.CTkFrame(result,fg_color="transparent"); row.pack(fill="x",padx=14,pady=(0,12))
        for label,key in [("Altyapıyı dinle","karaoke"),("Vokali dinle","vocals")]:
            ctk.CTkButton(row,text=label,height=34,width=150,fg_color="#23364a",command=lambda k=key:self.play_vocal_result(k)).pack(side="left",padx=(0,8))
        ctk.CTkButton(row,text="Klasörü aç",height=34,width=120,fg_color="#23364a",command=lambda:self.open_output(self.last_vocal_outputs["karaoke"]) if self.last_vocal_outputs.get("karaoke") else messagebox.showinfo(APP_NAME,"Henüz sonuç yok.")).pack(side="left")

    def play_vocal_result(self,key):
        path=self.last_vocal_outputs.get(key)
        if not path or not Path(path).is_file():
            messagebox.showinfo(APP_NAME,"Bu çıktı henüz mevcut değil."); return
        try:
            if os.name=="nt": os.startfile(str(path))
            else: webbrowser.open(Path(path).as_uri())
        except Exception as exc: messagebox.showerror(APP_NAME,str(exc))

'''+s[end:]
s=replace(s,'"keep_vocals": self.karaoke_keep_vocals.get(),','"keep_vocals": self.karaoke_keep_vocals.get(),\n            "preview": self.karaoke_preview.get(),')
s=replace(s,'        self.karaoke_btn.configure(state="disabled")','        self.last_vocal_outputs = {}\n        self.karaoke_btn.configure(state="disabled")')
start=s.index('            model = "htdemucs_ft"',s.index('    def karaoke_worker('))
end=s.index('            self.set_progress(self.karaoke_progress, 0.8)',start)
s=s[:start]+'''            sep_out = work / "stems"
            sep_out.mkdir(parents=True, exist_ok=True)
            quality = opts["quality"]
            if quality.startswith("Klasik"):
                if opts["preview"]:
                    clip = work / "preview.wav"
                    run_process([FFMPEG,"-v","error","-nostdin","-i",source_file,"-t","15","-c:a","pcm_s16le",clip],on_line=self.log,owner=self)
                    ai_input=clip
                else: ai_input=source_file
                cmd=[AI,"--repo",MODELS,"-d","cpu","--two-stems","vocals","-n","htdemucs","--shifts","0","--out",sep_out,ai_input]
            else:
                mode="pro" if quality.startswith("Stüdyo") else "fast"
                cmd=[VOCAL_ENGINE,"--mode",mode,"--models",MODELS,"--ffmpeg",FFMPEG,"--input",source_file,"--output",sep_out]
                if opts["preview"]: cmd.append("--preview")
            started=time.monotonic()
            self.set_widget(self.karaoke_status,text=f"{quality} · Ses ayrıştırılıyor...")
            def ai_progress(line):
                self.log(line)
                m=re.match(r"PROGRESS (\\d+)",line)
                if m:
                    percent=min(100,int(m.group(1)))
                    self.set_progress(self.karaoke_progress,0.2+0.65*percent/100)
                    self.set_widget(self.karaoke_status,text=f"{quality} · %{percent} · {int(time.monotonic()-started)} sn")
            run_process(cmd,on_line=ai_progress,owner=self)
'''+s[end:]
s=replace(s,'            karaoke_dst = unique_path(out / f"{base} - Karaoke.{fmt}")','            if opts["preview"]: base += " - Ön İzleme"\n            karaoke_dst = unique_path(out / f"{base} - Karaoke.{fmt}")')
s=replace(s,'            self.convert_or_copy(no_vocals[0], karaoke_dst)','            self.convert_or_copy(no_vocals[0], karaoke_dst)\n            outputs={"karaoke":karaoke_dst}')
s=replace(s,'                self.convert_or_copy(vocals[0], vocals_dst)','                self.convert_or_copy(vocals[0], vocals_dst)\n                outputs["vocals"]=vocals_dst\n            self.post(lambda o=outputs:setattr(self,"last_vocal_outputs",o))')
# Use shifts=0 to avoid unnecessary random augmentation in the multi-stem default.
s=replace(s,'cmd = [AI, "--repo", MODELS, "-d", "cpu", "-n", model, "--out", sep_out, source_file]','cmd = [AI, "--repo", MODELS, "-d", "cpu", "--shifts", "0" if opts["quality"] == "Dengeli" else "1", "-n", model, "--out", sep_out, source_file]')
# Existing test checks exact old string; use actual command construction.
s=replace(s,'self.set_progress(self.karaoke_progress, 0.8)','self.set_progress(self.karaoke_progress, 0.87)')
write(app,s)
p=SRC/"test_offline.py"
s=p.read_text(encoding="utf-8").replace("'ai/BatuAI.exe']","'ai/BatuAI.exe','vocal/BatuVocal.exe']").replace("self.assertIn('AI, \"--repo\", MODELS',text)","self.assertIn('VOCAL_ENGINE,',text)")
write(p,s)
p=SRC/"offline_runtime.py"
s=p.read_text(encoding="utf-8")
s=replace(s,"MODEL_FILES = (","MODEL_FILES = ('urktv-sep-fast-v2.onnx','sep-all-int8.onnx',")
s=replace(s,"[root/'ai'/'BatuAI.exe']","[root/'ai'/'BatuAI.exe',root/'vocal'/'BatuVocal.exe']")
write(p,s)
p=SRC/"browser.py"
s=p.read_text(encoding="utf-8").replace("v17.0","v18.0").replace("#17191e","#101825").replace("#303540","#23364a").replace("#b91c1c","#176b6b").replace("#232730","#0e1623")
write(p,s)
shutil.copy2(Path(__file__).with_name("vocal_engine.py"),SRC/"vocal_engine.py")
p=ROOT/"setup.iss"
s=p.read_text(encoding="utf-8").replace('"17.0"','"18.0"').replace("BATU_Studio_v17_FULL_Setup","BATU_Studio_v18_FULL_Setup")
write(p,s)
p=ROOT/"build_windows.py"
s=p.read_text(encoding="utf-8")
s=replace(s,"import hashlib","import hashlib\nimport v18_build")
s=replace(s,"bundle_tools(); bundle_models()","bundle_tools(); bundle_models(); v18_build.bundle_vocal_models(STAGE,fetch,hashfile)")
s=replace(s,"    test_frozen(STAGE)","    run(PY,SRC/'vocal_engine.py','--self-test',timeout=120)\n    freeze('BatuVocal','vocal_engine.py',['--console','--collect-all','onnxruntime','--copy-metadata','onnxruntime'],STAGE/'vocal')\n    test_frozen(STAGE)")
s=replace(s,"    print('Windows package smoke checks passed:'","        v18_build.test_vocal(root,wav,t,run,env)\n    print('Windows package smoke checks passed:'")
s=s.replace("BATU_Studio_v17_FULL_Setup","BATU_Studio_v18_FULL_Setup")
write(p,s)
shutil.copy2(Path(__file__).with_name("v18_build.py"),ROOT/"v18_build.py")
print("v18 source overlay applied and parsed.")
