"""GUI YouTube Auto (Tkinter bawaan Python — tidak perlu install tambahan).

Jalankan:  py main.py
"""
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, simpledialog, ttk

from yt_auto.config import VOICES, load_config, save_config
from yt_auto.niches import NICHES
from yt_auto.pipeline import run_loop, run_one, upload_existing
from yt_auto.uploader import channel_stats, publish_video


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YouTube Auto — Auto Video Maker + Auto Upload")
        self.geometry("780x560")
        self.cfg = load_config()
        self.scheduler_running = False
        self.last_video_id = None
        self.last_folder = None
        self._stop_event = threading.Event()
        self._build()

    def _build(self):
        pad = {"padx": 10, "pady": 4, "sticky": "w"}
        form = ttk.Frame(self)
        form.pack(fill="x", **{"padx": 8, "pady": 8})

        ttk.Label(form, text="Niche konten aman:").grid(row=0, column=0, **pad)
        self.niche = ttk.Combobox(
            form, values=[f"{k} — {v['label']}" for k, v in NICHES.items()],
            state="readonly", width=42)
        self.niche.grid(row=0, column=1, **pad)
        self.niche.current(list(NICHES).index(self.cfg.get("niche", "fakta_unik")))

        ttk.Label(form, text="Mode:").grid(row=1, column=0, **pad)
        self.mode = ttk.Combobox(form, values=["shorts", "long"], state="readonly", width=42)
        self.mode.grid(row=1, column=1, **pad)
        self.mode.set(self.cfg.get("mode", "shorts"))

        ttk.Label(form, text="Topik (kosong = acak):").grid(row=2, column=0, **pad)
        self.topic = ttk.Entry(form, width=44)
        self.topic.grid(row=2, column=1, **pad)

        ttk.Label(form, text="Suara:").grid(row=3, column=0, **pad)
        self.voice = ttk.Combobox(form, values=list(VOICES), state="readonly", width=42)
        self.voice.grid(row=3, column=1, **pad)
        inv = {v: k for k, v in VOICES.items()}
        self.voice.set(inv.get(self.cfg.get("voice", ""), "Pria - Ardi"))

        ttk.Label(form, text="Privasi upload:").grid(row=4, column=0, **pad)
        self.privacy = ttk.Combobox(
            form, values=["private", "unlisted", "public"], state="readonly", width=42)
        self.privacy.grid(row=4, column=1, **pad)
        self.privacy.set(self.cfg.get("privacy", "private"))
        ttk.Label(form, text="private = aman, review dulu sebelum publik",
                  foreground="#666").grid(row=4, column=2, **pad)

        ttk.Label(form, text="Nama channel:").grid(row=5, column=0, **pad)
        self.channel = ttk.Entry(form, width=44)
        self.channel.insert(0, self.cfg.get("channel_name", ""))
        self.channel.grid(row=5, column=1, **pad)

        btns = ttk.Frame(form)
        btns.grid(row=6, column=0, columnspan=3, pady=10, sticky="ew")
        ttk.Button(btns, text="1) Buat Video Saja", command=lambda: self._run(False)).pack(side="left", padx=4)
        ttk.Button(btns, text="2) Buat + Upload Otomatis", command=lambda: self._run(True)).pack(side="left", padx=4)
        self.sched_btn = ttk.Button(btns, text="Jadwalkan Harian (07/12/19)", command=self._toggle_schedule)
        self.sched_btn.pack(side="left", padx=4)
        ttk.Button(btns, text="Simpan Pengaturan", command=self._save).pack(side="left", padx=4)

        btns2 = ttk.Frame(form)
        btns2.grid(row=7, column=0, columnspan=3, pady=2, sticky="ew")
        ttk.Button(btns2, text="Upload Folder Terakhir (tanpa render ulang)",
                   command=self._upload_last).pack(side="left", padx=4)
        ttk.Button(btns2, text="Publish Video Terakhir (Publik)",
                   command=self._publish_last).pack(side="left", padx=4)
        ttk.Button(btns2, text="Statistik Channel", command=self._stats).pack(side="left", padx=4)

        ttk.Label(form, text="Jam jadwal (HH:MM, pisah koma):").grid(row=8, column=0, **pad)
        self.times = ttk.Entry(form, width=44)
        self.times.insert(0, ",".join(self.cfg.get("schedule", ["07:00", "12:00", "19:00"])))
        self.times.grid(row=8, column=1, **pad)

        self.logbox = scrolledtext.ScrolledText(self, height=18, state="disabled")
        self.logbox.pack(fill="both", expand=True, padx=8, pady=8)
        self.log("Aplikasi siap. Pilih niche, lalu klik 'Buat Video Saja' untuk tes pertama.")

    # ------------------------------------------------------------ util
    def log(self, msg):
        def _append():
            self.logbox.configure(state="normal")
            self.logbox.insert("end", str(msg) + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")
        self.after(0, _append)

    def _params(self):
        niche_key = self.niche.get().split(" — ")[0].strip()
        return {
            "niche": niche_key,
            "mode": self.mode.get(),
            "topic": self.topic.get().strip() or None,
            "voice": VOICES[self.voice.get()],
            "privacy": self.privacy.get(),
        }

    def _save(self):
        p = self._params()
        self.cfg.update({
            "niche": p["niche"], "mode": p["mode"], "voice": p["voice"],
            "privacy": p["privacy"], "channel_name": self.channel.get().strip(),
            "category_id": NICHES[p["niche"]]["category_id"],
            "schedule": [t.strip() for t in self.times.get().split(",") if t.strip()],
        })
        save_config(self.cfg)
        self.log("Pengaturan disimpan ke config.json")

    def _run(self, do_upload):
        self._save()

        def worker():
            try:
                res = run_one(do_upload=do_upload, log=self.log, **self._params())
                if res.get("video_id"):
                    self.last_video_id = res["video_id"]
                if res.get("video"):
                    self.last_folder = str(Path(res["video"]).parent)
                self.log("SELESAI. Cek folder output/.")
            except Exception as exc:
                self.log(f"ERROR: {exc}")
                self.after(0, lambda: messagebox.showerror("Error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.log("Proses dimulai di latar belakang...")

    def _thread(self, fn, done_msg="SELESAI."):
        def worker():
            try:
                fn()
                self.log(done_msg)
            except Exception as exc:
                self.log(f"ERROR: {exc}")
                self.after(0, lambda: messagebox.showerror("Error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _upload_last(self):
        if not self.last_folder:
            messagebox.showinfo("Upload Terakhir",
                                "Belum ada video yang dibuat sesi ini. Klik 'Buat Video Saja' dulu.")
            return
        folder, privacy = self.last_folder, self.privacy.get()
        self._thread(lambda: setattr(self, "last_video_id",
                                     upload_existing(folder, privacy=privacy, log=self.log)))

    def _publish_last(self):
        vid = self.last_video_id or simpledialog.askstring(
            "Publish video", "Masukkan Video ID (dari URL youtu.be/...):")
        if vid and vid.strip():
            self._thread(lambda: publish_video(vid.strip(), "public", log=self.log))

    def _stats(self):
        self.log("Mengambil statistik... (browser login izin tambahan mungkin terbuka pertama kali)")
        self._thread(lambda: channel_stats(log=self.log))

    def _toggle_schedule(self):
        if not self.scheduler_running:
            self._save()
            self._stop_event.clear()
            times = self.cfg["schedule"]
            p = self._params()

            def worker():
                run_loop(times, niche=p["niche"], mode=p["mode"], voice=p["voice"],
                         privacy="private", log=self.log,
                         should_stop=self._stop_event.is_set, publish_after=True)

            threading.Thread(target=worker, daemon=True).start()
            self.scheduler_running = True
            self.sched_btn.configure(text="Hentikan Jadwal")
            self.log(f"Scheduler aktif pukul {', '.join(times)} — biarkan aplikasi terbuka.")
        else:
            self._stop_event.set()
            self.scheduler_running = False
            self.sched_btn.configure(text="Jadwalkan Harian (07/12/19)")
            self.log("Scheduler dihentikan.")


if __name__ == "__main__":
    App().mainloop()
