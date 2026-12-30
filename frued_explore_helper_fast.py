import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from urllib.parse import urlsplit

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

CDP_URL = "http://127.0.0.1:9222"
EXPLORE_URL = "https://www.instagram.com/explore/"
DEFAULT_COMMENT = "برای پیدا کردن نت و آکورد آهنگ‌ها می‌تونی FRUED.IR رو ببینی."


class App:
    def __init__(self, root):
        self.root = root
        root.title("FRUED | دستیار اکسپلور")
        root.geometry("820x700")
        root.minsize(680, 560)
        self.busy = False
        self.links = []
        self.index = -1
        self.count = tk.StringVar(value="10")
        self.status = tk.StringVar(value="ابتدا Chrome را با پورت 9222 اجرا کن؛ سپس اتصال را بررسی کن.")

        main = ttk.Frame(root, padding=14)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="دستیار اکسپلور FRUED", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(main, text="لینک‌های قابل مشاهده را سریع جمع می‌کند؛ متن ثابت را کپی می‌کند و ارسال کامنت با تأیید دستی توست.", wraplength=770).pack(anchor="w", pady=(5, 12))

        bar = ttk.Frame(main); bar.pack(fill="x")
        ttk.Label(bar, text="تعداد لینک:").pack(side="left")
        ttk.Entry(bar, textvariable=self.count, width=6).pack(side="left", padx=6)
        ttk.Button(bar, text="۱) بررسی اتصال و بازکردن اکسپلور", command=self.connect).pack(side="left", padx=5)
        ttk.Button(bar, text="۲) جمع‌آوری لینک‌ها", command=self.collect).pack(side="left", padx=5)

        ttk.Label(main, text="متن ثابت کامنت:").pack(anchor="w", pady=(14, 4))
        self.comment = tk.Text(main, height=4, wrap="word", font=("Segoe UI", 10))
        self.comment.pack(fill="x")
        self.comment.insert("1.0", DEFAULT_COMMENT)

        ttk.Label(main, text="لینک‌های پیدا شده (برای بازکردن دوبار کلیک کن):").pack(anchor="w", pady=(12, 4))
        self.listbox = tk.Listbox(main, height=14, font=("Segoe UI", 9))
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<Double-Button-1>", self.open_selected)

        buttons = ttk.Frame(main); buttons.pack(fill="x", pady=9)
        ttk.Button(buttons, text="بازکردن انتخاب‌شده + کپی متن", command=self.open_selected).pack(side="left")
        ttk.Button(buttons, text="بعدی + کپی متن", command=self.open_next).pack(side="left", padx=7)
        ttk.Button(buttons, text="فقط کپی متن", command=self.copy_comment).pack(side="left")
        ttk.Label(main, textvariable=self.status, foreground="#1f6aa5", wraplength=770).pack(anchor="w", pady=(4, 0))
        ttk.Label(main, text="برای جلوگیری از کامنت‌گذاری انبوه و اسپم، برنامه متن را فقط کپی می‌کند؛ بررسی و ارسال هر کامنت دستی است.", foreground="#777", wraplength=770).pack(anchor="w", pady=(8, 0))
        root.protocol("WM_DELETE_WINDOW", root.destroy)

    def set_status(self, msg):
        self.root.after(0, lambda: self.status.set(msg))

    def run_worker(self, fn, *args):
        if self.busy:
            return
        if sync_playwright is None:
            messagebox.showerror("Playwright نصب نیست", "در محیط venv اجرا کن: pip install playwright")
            return
        self.busy = True
        threading.Thread(target=self._worker_wrapper, args=(fn, args), daemon=True).start()

    def _worker_wrapper(self, fn, args):
        try:
            fn(*args)
        except Exception as e:
            self.set_status(f"خطا: {e}")
        finally:
            self.busy = False

    def connect(self):
        self.run_worker(self._connect_worker)

    def _connect_worker(self):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(CDP_URL, timeout=12000)
            if not browser.contexts:
                raise RuntimeError("Chrome متصل شد اما پروفایلی پیدا نشد.")
            ctx = browser.contexts[0]
            pages = ctx.pages
            page = next((x for x in pages if "instagram.com" in x.url), pages[0] if pages else ctx.new_page())
            page.bring_to_front()
            if "instagram.com" not in page.url:
                page.goto(EXPLORE_URL, wait_until="domcontentloaded", timeout=30000)
        self.set_status("اتصال موفق است. اگر وارد اینستاگرام هستی، حالا جمع‌آوری لینک‌ها را بزن.")

    def collect(self):
        try:
            n = int(self.count.get().strip())
            if not 1 <= n <= 100:
                raise ValueError
        except ValueError:
            messagebox.showerror("تعداد نامعتبر", "عدد بین ۱ تا ۱۰۰ وارد کن.")
            return
        self.run_worker(self._collect_worker, n)

    def _collect_worker(self, target):
        found, seen = [], set()
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(CDP_URL, timeout=12000)
            if not browser.contexts:
                raise RuntimeError("پروفایل Chrome پیدا نشد.")
            ctx = browser.contexts[0]
            pages = ctx.pages
            page = next((x for x in pages if "instagram.com" in x.url), pages[0] if pages else ctx.new_page())
            page.bring_to_front()
            if "/explore" not in page.url:
                page.goto(EXPLORE_URL, wait_until="domcontentloaded", timeout=30000)
            self.set_status("در حال جمع‌آوری لینک‌های قابل مشاهده…")
            for _ in range(10):
                hrefs = page.locator('a[href*="/reel/"], a[href*="/p/"]').evaluate_all("els => els.map(a => a.href)")
                for href in hrefs:
                    parts = urlsplit(href)
                    clean = f"https://www.instagram.com{parts.path.rstrip('/')}/"
                    if ("/reel/" in parts.path or "/p/" in parts.path) and clean not in seen:
                        seen.add(clean); found.append(clean)
                        if len(found) >= target: break
                if len(found) >= target: break
                page.mouse.wheel(0, 700)
                time.sleep(0.8)
        self.links = found[:target]
        self.index = -1
        self.root.after(0, self.refresh_list)
        self.set_status(f"{len(self.links)} لینک جمع شد." if self.links else "لینکی پیدا نشد؛ مطمئن شو اکسپلور بارگذاری شده است.")

    def refresh_list(self):
        self.listbox.delete(0, "end")
        for i, link in enumerate(self.links, 1):
            self.listbox.insert("end", f"{i}. {link}")

    def get_comment(self):
        return self.comment.get("1.0", "end").strip()

    def copy_comment(self):
        value = self.get_comment()
        if not value:
            messagebox.showwarning("متن خالی", "متن کامنت را وارد کن."); return
        self.root.clipboard_clear(); self.root.clipboard_append(value); self.root.update()
        self.status.set("متن کامنت کپی شد؛ در صورت مرتبط بودن، دستی وارد و ارسال کن.")

    def open_selected(self, event=None):
        selection = self.listbox.curselection()
        if not selection:
            messagebox.showinfo("انتخاب لینک", "یک لینک را از فهرست انتخاب کن."); return
        self.open_index(selection[0])

    def open_next(self):
        self.open_index(self.index + 1)

    def open_index(self, i):
        if not 0 <= i < len(self.links):
            self.status.set("به انتهای فهرست رسیدی."); return
        comment = self.get_comment()
        if not comment:
            messagebox.showwarning("متن خالی", "متن کامنت را وارد کن."); return
        self.root.clipboard_clear(); self.root.clipboard_append(comment); self.root.update()
        self.index = i
        self.listbox.selection_clear(0, "end"); self.listbox.selection_set(i); self.listbox.activate(i)
        self.run_worker(self._open_worker, self.links[i])
        self.status.set(f"لینک {i+1} باز می‌شود؛ متن کامنت کپی شد. ارسال با خودت است.")

    def _open_worker(self, url):
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(CDP_URL, timeout=12000)
            if not browser.contexts: raise RuntimeError("پروفایل Chrome پیدا نشد.")
            ctx = browser.contexts[0]
            pages = ctx.pages
            page = next((x for x in pages if "instagram.com" in x.url), pages[0] if pages else ctx.new_page())
            page.bring_to_front()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
