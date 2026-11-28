"""삼성닷컴 냉장고 수집기 - 실행 버튼 창

[테스트 수집]  상품 2개   -> 삼성닷컴_테스트.csv
[전체 수집]    페이지 전체 -> 삼성닷컴_전체.csv
실제 수집은 run_samsung_test.py 가 한다. 이 창은 버튼과 진행 로그만 담당한다.
"""
import os
import sys
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

HERE   = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "run_samsung_test.py")
PYTHON = os.path.join(os.path.dirname(sys.executable), "python.exe")   # pythonw 로 떠도 python 으로 실행
FILES  = {"test": "삼성닷컴_테스트.csv", "all": "삼성닷컴_전체.csv"}
NOISE  = ("IPKernelApp", "without encryption", "manager-provisioned", "Exception ignored",
          "Traceback", "undetected_chromedriver", "self.quit()", "time.sleep(0.1)", "WinError 6")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("삼성닷컴 냉장고 수집기")
        self.geometry("760x520")
        self.minsize(600, 400)
        self.proc, self.mode, self.q = None, None, queue.Queue()

        font = ("맑은 고딕", 10)
        style = ttk.Style(self)
        style.configure("TButton", font=("맑은 고딕", 11), padding=(14, 8))

        top = ttk.Frame(self, padding=12)
        top.pack(fill="x")
        self.btn_test = ttk.Button(top, text="▶ 테스트 수집 (상품 2개)", command=lambda: self.run("test"))
        self.btn_all  = ttk.Button(top, text="▶ 전체 수집",            command=lambda: self.run("all"))
        self.btn_stop = ttk.Button(top, text="■ 중지", command=self.stop, state="disabled")
        self.btn_test.pack(side="left")
        self.btn_all.pack(side="left", padx=8)
        self.btn_stop.pack(side="left")

        ttk.Button(top, text="폴더 열기", command=lambda: os.startfile(HERE)).pack(side="right")
        self.btn_csv = ttk.Button(top, text="결과 CSV 열기", command=self.open_csv)
        self.btn_csv.pack(side="right", padx=8)

        self.status = tk.StringVar(value="버튼을 눌러 수집을 시작하세요.")
        ttk.Label(self, textvariable=self.status, font=("맑은 고딕", 10, "bold"),
                  padding=(12, 0)).pack(fill="x")
        self.bar = ttk.Progressbar(self, mode="indeterminate")
        self.bar.pack(fill="x", padx=12, pady=6)

        frm = ttk.Frame(self, padding=(12, 0, 12, 12))
        frm.pack(fill="both", expand=True)
        self.log = tk.Text(frm, font=("Consolas", 10), wrap="none", state="disabled",
                           bg="#1e1e1e", fg="#d4d4d4", insertbackground="#d4d4d4")
        sb = ttk.Scrollbar(frm, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("ok", foreground="#6a9955")
        self.log.tag_configure("err", foreground="#f48771")

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll)

    # ── 실행 ────────────────────────────────────────────────
    def run(self, mode):
        if self.proc:
            return
        if mode == "all" and not messagebox.askyesno(
                "전체 수집", "페이지 전체(약 88개 상품, 옵션별 200행 이상)를 수집합니다.\n"
                             "5분 정도 걸립니다. 진행할까요?"):
            return
        self.mode = mode
        self.write(f"\n===== {'테스트' if mode == 'test' else '전체'} 수집 시작 =====\n")
        args = [PYTHON, "-u", RUNNER] + (["all"] if mode == "all" else [])
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen(args, cwd=HERE, env=env, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self.reader, args=(self.proc,), daemon=True).start()
        self.set_running(True)
        self.status.set("수집 중... Chrome 창을 닫지 마세요.")

    def reader(self, proc):
        for raw in proc.stdout:
            self.q.put(("line", raw.decode("utf-8", "replace")))
        self.q.put(("done", proc.wait()))

    def stop(self):
        if self.proc and messagebox.askyesno("중지", "수집을 중지할까요?"):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           creationflags=subprocess.CREATE_NO_WINDOW)

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "line":
                    if not any(n in val for n in NOISE) and not val.strip().startswith(("File \"", "^", "+ ")):
                        tag = "ok" if "[완료]" in val else "err" if ("[실패]" in val or "Error" in val) else None
                        self.write(val, tag)
                else:
                    self.finish(val)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def finish(self, code):
        self.proc = None
        self.set_running(False)
        if code == 0:
            self.status.set(f"완료 - {FILES[self.mode]} 저장됨")
            self.write("===== 완료 =====\n", "ok")
        else:
            self.status.set("실패 또는 중지됨 - 아래 로그를 확인하세요.")
            self.write(f"===== 종료 (코드 {code}) =====\n", "err")

    # ── 보조 ────────────────────────────────────────────────
    def set_running(self, on):
        for b in (self.btn_test, self.btn_all):
            b.configure(state="disabled" if on else "normal")
        self.btn_stop.configure(state="normal" if on else "disabled")
        self.bar.start(12) if on else self.bar.stop()

    def write(self, text, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def open_csv(self):
        names = [FILES[self.mode]] if self.mode else []
        names += [n for n in FILES.values() if n not in names]
        for n in names:
            p = os.path.join(HERE, n)
            if os.path.exists(p):
                os.startfile(p)
                return
        messagebox.showinfo("결과 없음", "아직 저장된 CSV 가 없습니다.")

    def on_close(self):
        if self.proc:
            if not messagebox.askyesno("종료", "수집 중입니다. 중지하고 닫을까요?"):
                return
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                           creationflags=subprocess.CREATE_NO_WINDOW)
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
