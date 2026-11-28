"""삼성닷컴 신규/단종 모니터링 - 실행 버튼 창

[모니터링 실행] 을 누르면 run_monitoring.py 가 노트북을 실행한다.
이 창은 버튼, 진행 로그, 결과 파일 열기만 담당한다.
"""
import os
import sys
import glob
import queue
import datetime
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox

HERE   = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "run_monitoring.py")
PYTHON = os.path.join(os.path.dirname(sys.executable), "python.exe")   # pythonw 로 떠도 python 으로 실행
CHANGE = os.path.join(HERE, "변경사항", "변경사항.csv")
NOISE  = ("IPKernelApp", "without encryption", "manager-provisioned", "Exception ignored",
          "Traceback", "undetected_chromedriver", "self.quit()", "time.sleep(0.1)", "WinError 6")


def today_report():
    return os.path.join(HERE, f"삼성닷컴Monitoring_report_{datetime.datetime.now():%Y_%m_%d}.txt")


def latest(pattern):
    files = sorted(glob.glob(os.path.join(HERE, pattern)))
    return files[-1] if files else None


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("삼성닷컴 신규/단종 모니터링 (냉장고)")
        self.geometry("820x560")
        self.minsize(640, 420)
        self.proc, self.q = None, queue.Queue()

        ttk.Style(self).configure("TButton", font=("맑은 고딕", 11), padding=(14, 8))

        top = ttk.Frame(self, padding=12)
        top.pack(fill="x")
        self.btn_run  = ttk.Button(top, text="▶ 모니터링 실행", command=self.run)
        self.btn_stop = ttk.Button(top, text="■ 중지", command=self.stop, state="disabled")
        self.btn_run.pack(side="left")
        self.btn_stop.pack(side="left", padx=8)

        ttk.Button(top, text="폴더 열기", command=lambda: os.startfile(HERE)).pack(side="right")
        ttk.Button(top, text="변경사항.csv", command=lambda: self.open(CHANGE)).pack(side="right", padx=8)
        ttk.Button(top, text="보고서 열기",
                   command=lambda: self.open(latest("삼성닷컴Monitoring_report_*.txt"))).pack(side="right")

        self.status = tk.StringVar(value=self.idle_text())
        ttk.Label(self, textvariable=self.status, font=("맑은 고딕", 10, "bold"),
                  padding=(12, 0)).pack(fill="x")
        self.bar = ttk.Progressbar(self, mode="indeterminate")
        self.bar.pack(fill="x", padx=12, pady=6)

        frm = ttk.Frame(self, padding=(12, 0, 12, 12))
        frm.pack(fill="both", expand=True)
        self.log = tk.Text(frm, font=("Consolas", 10), wrap="none", state="disabled",
                           bg="#1e1e1e", fg="#d4d4d4")
        sb = ttk.Scrollbar(frm, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("ok", foreground="#6a9955")
        self.log.tag_configure("err", foreground="#f48771")
        self.log.tag_configure("head", foreground="#4fc1ff")

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.poll)

    def idle_text(self):
        r = latest("삼성닷컴Monitoring_report_*.txt")
        last = os.path.basename(r).replace("삼성닷컴Monitoring_report_", "").replace(".txt", "") if r else "없음"
        return f"[모니터링 실행] 을 누르세요.   마지막 보고서 : {last}"

    # ── 실행 ────────────────────────────────────────────────
    def run(self):
        if self.proc:
            return
        if os.path.exists(today_report()) and not messagebox.askyesno(
                "오늘 이미 실행함",
                "오늘 이미 모니터링을 실행했습니다.\n"
                "다시 실행하면 같은 기준 DB 와 대조하므로\n"
                "변경사항.csv 에 오늘 내용이 한 번 더 기록됩니다.\n\n계속할까요?"):
            return
        self.write(f"\n===== 모니터링 시작 {datetime.datetime.now():%Y-%m-%d %H:%M:%S} =====\n", "head")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        self.proc = subprocess.Popen([PYTHON, "-u", RUNNER], cwd=HERE, env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self.reader, args=(self.proc,), daemon=True).start()
        self.set_running(True)
        self.status.set("모니터링 중... Chrome 창을 닫지 마세요. (약 1분)")

    def reader(self, proc):
        for raw in proc.stdout:
            self.q.put(("line", raw.decode("utf-8", "replace")))
        self.q.put(("done", proc.wait()))

    def stop(self):
        if self.proc and messagebox.askyesno("중지", "모니터링을 중지할까요?"):
            self.kill()

    def kill(self):
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)],
                       creationflags=subprocess.CREATE_NO_WINDOW)

    def poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "line":
                    if any(n in val for n in NOISE) or val.strip().startswith(("File \"", "^")):
                        continue
                    tag = ("ok" if "[완료]" in val else
                           "err" if ("[실패]" in val or "Error" in val) else
                           "head" if val.startswith("■") else None)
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
            self.status.set("완료 - 보고서와 변경사항.csv 가 업데이트되었습니다.")
        else:
            self.status.set("실패 또는 중지됨 - 아래 로그를 확인하세요.")
            self.write(f"===== 종료 (코드 {code}) =====\n", "err")

    # ── 보조 ────────────────────────────────────────────────
    def set_running(self, on):
        self.btn_run.configure(state="disabled" if on else "normal")
        self.btn_stop.configure(state="normal" if on else "disabled")
        self.bar.start(12) if on else self.bar.stop()

    def write(self, text, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def open(self, path):
        if path and os.path.exists(path):
            os.startfile(path)
        else:
            messagebox.showinfo("파일 없음", "아직 만들어진 파일이 없습니다.")

    def on_close(self):
        if self.proc:
            if not messagebox.askyesno("종료", "모니터링 중입니다. 중지하고 닫을까요?"):
                return
            self.kill()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
