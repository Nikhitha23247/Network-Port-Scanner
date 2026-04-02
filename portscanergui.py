import socket
import threading
import time
import queue
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

COMMON_PORTS = {
    21: 'FTP', 22: 'SSH', 23: 'Telnet', 25: 'SMTP', 53: 'DNS',
    80: 'HTTP', 110: 'POP3', 143: 'IMAP', 443: 'HTTPS',
    3306: 'MySQL', 3389: 'RDP', 5900: 'VNC', 8080: 'HTTP-Alt'
}
class PortScanner:
    def __init__(self, target, start, end):
        self.target = target
        self.start = start
        self.end = end
        self.timeout = 0.5
        self.max_threads = 200

        self.queue = queue.Queue()
        self.stop_flag = False
        self.open_ports = []

        self.total = end - start + 1
        self.scanned = 0

    def scan_port(self, port):
        if self.stop_flag:
            return

        try:
            s = socket.socket()
            s.settimeout(self.timeout)

            result = s.connect_ex((self.target, port))

            if result == 0:
                service = COMMON_PORTS.get(port, "Unknown")

                banner = "No banner"
                try:
                    s.sendall(b"HEAD / HTTP/1.0\r\n\r\n")
                    banner = s.recv(1024).decode(errors="ignore").split("\n")[0]
                except:
                    pass

                self.open_ports.append((port, service, banner))
                self.queue.put(("open", port, service, banner))

            else:
                # 👇 SHOW CLOSED PORTS (so UI is never empty)
                self.queue.put(("closed", port, None, None))

            s.close()

        except:
            pass

        self.scanned += 1
        self.queue.put(("progress", self.scanned, self.total))

    def run(self):
        threads = []
        sem = threading.Semaphore(self.max_threads)

        for port in range(self.start, self.end + 1):
            if self.stop_flag:
                break

            sem.acquire()
            t = threading.Thread(target=self.worker, args=(port, sem), daemon=True)
            t.start()
            threads.append(t)

        for t in threads:
            t.join()

        self.queue.put(("done", None, None))

    def worker(self, port, sem):
        self.scan_port(port)
        sem.release()

    def stop(self):
        self.stop_flag = True

class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Advanced Network Port Scanner")
        self.geometry("800x550")
        self.configure(bg="#f4f6f7")

        self.build_ui()

    def build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        frame = ttk.LabelFrame(self, text="Scan Settings", padding=10)
        frame.pack(fill="x", padx=10, pady=10)

        ttk.Label(frame, text="Target:").grid(row=0, column=0, padx=5)
        self.target = ttk.Entry(frame, width=25)
        self.target.grid(row=0, column=1)

        ttk.Label(frame, text="Start Port:").grid(row=0, column=2)
        self.start = ttk.Entry(frame, width=10)
        self.start.insert(0, "1")
        self.start.grid(row=0, column=3)

        ttk.Label(frame, text="End Port:").grid(row=0, column=4)
        self.end = ttk.Entry(frame, width=10)
        self.end.insert(0, "100")
        self.end.grid(row=0, column=5)

        btn_frame = ttk.Frame(self, padding=10)
        btn_frame.pack()

        self.start_btn = ttk.Button(btn_frame, text="▶ Start", command=self.start_scan)
        self.start_btn.grid(row=0, column=0, padx=10)

        self.stop_btn = ttk.Button(btn_frame, text="⏹ Stop", command=self.stop_scan, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=10)

        self.save_btn = ttk.Button(btn_frame, text="💾 Save", command=self.save, state="disabled")
        self.save_btn.grid(row=0, column=2, padx=10)

        self.status = tk.StringVar(value="Idle")
        ttk.Label(self, textvariable=self.status).pack()

        self.progress = ttk.Progressbar(self, length=600)
        self.progress.pack(pady=5)

        frame2 = ttk.Frame(self)
        frame2.pack(fill="both", expand=True, padx=10, pady=10)

        self.text = tk.Text(frame2, font=("Consolas", 10))
        self.text.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(frame2, command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.config(yscrollcommand=scroll.set)

        self.text.tag_config("open", foreground="green")
        self.text.tag_config("closed", foreground="gray")

    def start_scan(self):
        try:
            target_input = self.target.get().strip()
            target = socket.gethostbyname(target_input)

            start = int(self.start.get())
            end = int(self.end.get())
        except:
            messagebox.showerror("Error", "Invalid input")
            return

        self.text.delete(1.0, tk.END)

        self.text.insert(tk.END, f"Scanning {target_input} ({target})\n\n")

        self.scanner = PortScanner(target, start, end)

        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")

        self.start_time = time.time()

        threading.Thread(target=self.scanner.run, daemon=True).start()
        self.after(50, self.update_ui)

    def stop_scan(self):
        self.scanner.stop()
        self.status.set("Stopping...")

    def update_ui(self):
        try:
            while True:
                msg = self.scanner.queue.get_nowait()

                if msg[0] == "open":
                    _, port, service, banner = msg
                    self.text.insert(tk.END,
                                     f"[OPEN] {port} ({service}) | {banner}\n",
                                     "open")

                elif msg[0] == "closed":
                    _, port, _, _ = msg
                    self.text.insert(tk.END,
                                     f"[CLOSED] {port}\n",
                                     "closed")

                elif msg[0] == "progress":
                    scanned, total = msg[1], msg[2]
                    self.progress["maximum"] = total
                    self.progress["value"] = scanned

                    elapsed = time.time() - self.start_time
                    speed = scanned / elapsed if elapsed > 0 else 0
                    self.status.set(f"{scanned}/{total} | {speed:.1f} ports/sec")

                elif msg[0] == "done":
                    self.status.set("Completed")
                    self.start_btn.config(state="normal")
                    self.stop_btn.config(state="disabled")
                    self.save_btn.config(state="normal")
                    return

                self.text.see(tk.END)
                self.text.update_idletasks()

        except queue.Empty:
            pass

        self.after(50, self.update_ui)

    def save(self):
        file = filedialog.asksaveasfilename(defaultextension=".txt")
        if file:
            with open(file, "w") as f:
                for p in sorted(self.scanner.open_ports):
                    f.write(f"{p[0]} {p[1]} {p[2]}\n")

if __name__ == "__main__":
    app = App()
    app.mainloop()
