from pathlib import Path
import json
import queue
import shutil
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from src.utils import ensure_project_dirs, load_config, project_path
from src.ocr_engine import SUPPORTED_EXTENSIONS
from src.pipeline import process_files
from src.classifier import train_classifier, classify_text


THEMES = {
    "dark": {
        "bg": "#17191d", "panel": "#202329", "panel2": "#292d34",
        "text": "#ece9e3", "muted": "#a5a7ad", "accent": "#9bb8d5",
        "accent_text": "#17202a", "green": "#86b99d", "border": "#343943",
        "input": "#252a31", "fog": "#26394d", "footer": "#121418"
    },
    "light": {
        "bg": "#f5f4f1", "panel": "#ffffff", "panel2": "#eeece7",
        "text": "#292b30", "muted": "#666b73", "accent": "#496987",
        "accent_text": "#ffffff", "green": "#35664f", "border": "#dedbd4",
        "input": "#ffffff", "fog": "#dce7f0", "footer": "#ebe9e4"
    }
}


class DocuMindApp(tk.Tk):
    def __init__(self):
        super().__init__()
        ensure_project_dirs()
        self.title("DocuMind AI | Document Intelligence")
        self.geometry("1180x780")
        self.minsize(960, 650)
        self.theme_name = load_config().get("ui", {}).get("theme", "dark")
        if self.theme_name not in THEMES:
            self.theme_name = "dark"
        self.c = THEMES[self.theme_name]
        self.jobs = queue.Queue()
        self.input_dir = project_path(load_config()["input_dir"])
        self.current_page = "home"
        self.chat_messages = []
        self.chat_draft = ""
        self.latest_sources = []
        self.active_job_label = None
        self.job_running = False
        self._style()
        self._build_shell()
        self.show_page("home")
        self.after(120, self._poll_jobs)
        self.refresh_files()

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background=self.c["panel"], foreground=self.c["text"],
                        fieldbackground=self.c["panel"], rowheight=31, borderwidth=0,
                        font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=self.c["panel2"],
                        foreground=self.c["muted"], relief="flat", font=("Segoe UI", 8, "bold"))
        style.map("Treeview", background=[("selected", self.c["fog"])],
                  foreground=[("selected", self.c["text"])])
        style.configure("TProgressbar", troughcolor=self.c["panel2"],
                        background=self.c["accent"], bordercolor=self.c["panel2"])

    def _rebuild_ui(self):
        if hasattr(self, "question_entry") and self.question_entry.winfo_exists():
            self.chat_draft = self.question_entry.get()
        for child in self.winfo_children():
            child.destroy()
        self.c = THEMES[self.theme_name]
        self.configure(bg=self.c["bg"])
        self._style()
        self._build_shell()
        self.show_page(self.current_page)
        self.refresh_files()
        if self.active_job_label:
            self.status_label.config(text="● WORKING", fg=self.c["accent"])
            self.set_status(self.active_job_label)

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        config_path = project_path("config.json")
        config = load_config()
        config.setdefault("ui", {})["theme"] = self.theme_name
        config_path.write_text(json.dumps(config, indent=4) + "\n", encoding="utf-8")
        self._rebuild_ui()

    def _build_shell(self):
        self.configure(bg=self.c["bg"])
        header = tk.Frame(self, bg=self.c["bg"], padx=30, pady=19)
        header.pack(fill="x")
        brand = tk.Frame(header, bg=self.c["bg"])
        brand.pack(side="left")
        tk.Label(brand, text="DocuMind", bg=self.c["bg"], fg=self.c["text"],
                 font=("Segoe UI", 21, "bold")).pack(side="left")
        tk.Label(brand, text=" AI", bg=self.c["bg"], fg=self.c["accent"],
                 font=("Segoe UI", 21, "bold")).pack(side="left")
        tk.Label(header, text="YOUR PRIVATE DOCUMENT WORKSPACE",
                 bg=self.c["bg"], fg=self.c["muted"],
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=20, pady=(9, 0))
        self.theme_button = self._button(header, "☼  Light theme" if self.theme_name == "dark" else "☾  Dark theme",
                                         self.toggle_theme)
        self.theme_button.pack(side="right", padx=(10, 0), pady=(3, 0))
        self.status_label = tk.Label(header, text="● LOCAL WORKSPACE", bg=self.c["bg"],
                                     fg=self.c["green"], font=("Segoe UI", 8, "bold"))
        self.status_label.pack(side="right", pady=(8, 0))

        body = tk.Frame(self, bg=self.c["bg"])
        body.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self.sidebar = tk.Frame(body, bg=self.c["panel"], width=205, padx=13, pady=17,
                                highlightthickness=1, highlightbackground=self.c["border"])
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text="WORKSPACE", bg=self.c["panel"], fg=self.c["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10, pady=(2, 13))
        for key, label in [("home", "⌂   Overview"), ("documents", "▤   Documents"),
                           ("chat", "◌   Ask documents"), ("model", "⚙   Document tools")]:
            active = key == self.current_page
            self._button(self.sidebar, label, lambda k=key: self.show_page(k),
                         primary=active, full=True).pack(fill="x", pady=3)
        tk.Frame(self.sidebar, bg=self.c["border"], height=1).pack(fill="x", pady=19)
        tk.Label(self.sidebar, text="LOCAL AI MODELS", bg=self.c["panel"], fg=self.c["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10)
        cfg = load_config().get("rag", {})
        model_text = f"Chat\n{cfg.get('chat_model', 'Not configured')}\n\nEmbeddings\n{cfg.get('embedding_model', 'Not configured')}"
        tk.Label(self.sidebar, text=model_text, bg=self.c["panel"], fg=self.c["muted"],
                 justify="left", wraplength=165, font=("Segoe UI", 8)).pack(anchor="w", padx=10, pady=10)
        tk.Label(self.sidebar, text="Runs locally with your\nconfigured models.",
                 bg=self.c["panel"], fg=self.c["muted"], justify="left",
                 font=("Segoe UI", 8)).pack(side="bottom", anchor="w", padx=10, pady=6)

        self.content = tk.Frame(body, bg=self.c["bg"], padx=28, pady=10)
        self.content.pack(side="left", fill="both", expand=True)
        self._add_fog_accent()
        self.footer = tk.Label(self, text="Ready", bg=self.c["footer"], fg=self.c["muted"],
                               anchor="w", padx=20, pady=8, font=("Segoe UI", 8))
        self.footer.pack(fill="x", side="bottom")

    def _add_fog_accent(self):
        """A quiet blue feather-like line motif in the lower-right background."""
        canvas = tk.Canvas(self.content, width=260, height=185, bg=self.c["bg"],
                           highlightthickness=0, bd=0)
        canvas.place(relx=1.0, rely=1.0, anchor="se")
        # Canvas.lower() lowers canvas items; use Tcl window stacking to
        # place this background widget behind the other content widgets.
        canvas.tk.call("lower", canvas._w)
        fog = self.c["fog"]
        # A long curved feather shaft and fine barbs; low contrast keeps text readable.
        canvas.create_line(42, 160, 105, 112, 164, 65, 226, 18,
                           smooth=True, splinesteps=24, fill=fog, width=5)
        for i in range(9):
            x = 66 + i * 16
            y = 143 - i * 12
            canvas.create_line(x, y, x - 29, y - 24, x - 44, y - 27,
                               smooth=True, fill=fog, width=2)
            canvas.create_line(x + 2, y - 2, x + 28, y - 24, x + 39, y - 27,
                               smooth=True, fill=fog, width=2)
        canvas.create_line(100, 180, 160, 132, 220, 84, 255, 54,
                           smooth=True, fill=fog, width=2)

    def _button(self, parent, label, command, primary=False, full=False):
        bg = self.c["accent"] if primary else self.c["panel2"]
        fg = self.c["accent_text"] if primary else self.c["text"]
        button = tk.Button(parent, text=label, command=command, anchor="w" if full else "center",
                           bg=bg, fg=fg, activebackground=self.c["fog"],
                           activeforeground=self.c["text"], relief="flat", bd=0,
                           padx=14, pady=10, font=("Segoe UI", 9, "bold"),
                           cursor="hand2", highlightthickness=0)
        return button

    def clear_content(self):
        for child in self.content.winfo_children():
            if not isinstance(child, tk.Canvas):
                child.destroy()

    @staticmethod
    def _responsive_wrap(label, event):
        # Recalculate from the actual widget width instead of relying on a
        # desktop-sized constant that clips text in narrower windows.
        label.configure(wraplength=max(220, event.width - 8))

    def title_block(self, title, subtitle):
        tk.Label(self.content, text=title, bg=self.c["bg"], fg=self.c["text"],
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", fill="x")
        detail = tk.Label(self.content, text=subtitle, bg=self.c["bg"], fg=self.c["muted"],
                          font=("Segoe UI", 10), justify="left", anchor="w")
        detail.pack(anchor="w", fill="x", pady=(5, 20))
        detail.bind("<Configure>", lambda event, widget=detail: self._responsive_wrap(widget, event))

    def card(self, parent, title, detail):
        frame = tk.Frame(parent, bg=self.c["panel"], padx=18, pady=15,
                         highlightthickness=1, highlightbackground=self.c["border"])
        tk.Label(frame, text=title, bg=self.c["panel"], fg=self.c["text"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        detail_label = tk.Label(frame, text=detail, bg=self.c["panel"], fg=self.c["muted"],
                                font=("Segoe UI", 9), justify="left", anchor="w")
        detail_label.pack(anchor="w", fill="x", pady=(6, 0))
        detail_label.bind("<Configure>", lambda event, widget=detail_label: self._responsive_wrap(widget, event))
        return frame

    def _section_label(self, parent, text):
        tk.Label(parent, text=text, bg=self.c["bg"], fg=self.c["muted"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(17, 7))

    def show_page(self, page):
        if getattr(self, "current_page", None) == "chat" and hasattr(self, "question_entry") and self.question_entry.winfo_exists():
            self.chat_draft = self.question_entry.get()
        self.current_page = page
        self.clear_content()
        if page == "home":
            self._home_page()
        elif page == "documents":
            self._documents_page()
        elif page == "chat":
            self._chat_page()
        elif page == "model":
            self._model_page()
        # Refresh sidebar active state.
        for child in self.sidebar.winfo_children():
            if isinstance(child, tk.Button):
                label = child.cget("text")
                is_active = (page == "home" and "Overview" in label or
                             page == "documents" and "Documents" in label or
                             page == "chat" and "Ask documents" in label or
                             page == "model" and "Document tools" in label)
                child.configure(bg=self.c["accent"] if is_active else self.c["panel2"],
                                fg=self.c["accent_text"] if is_active else self.c["text"])

    def _home_page(self):
        self.title_block("A clearer way to work with documents",
                         "Extract text, organize files and ask questions using your local AI models. Optional tools are available when you need them.")
        for title, detail in [
            ("DOCUMENT EXTRACTION", "PDFs · Word documents · text files · Markdown · images"),
            ("OPTIONAL CLASSIFICATION", "Sort extracted text into categories when you have a useful labelled dataset."),
            ("RETRIEVAL + GENERATION", "Find relevant passages and ask questions grounded in your documents.")
        ]:
            self.card(self.content, title, detail).pack(fill="x", pady=5)
        self._section_label(self.content, "QUICK ACTIONS")
        actions = tk.Frame(self.content, bg=self.c["bg"])
        actions.pack(anchor="w")
        self._button(actions, "＋ Add documents", self.add_files, True).pack(side="left", padx=(0, 8))
        self._button(actions, "Process files", self.process_documents).pack(side="left", padx=4)
        self._button(actions, "Index knowledge", self.index_documents).pack(side="left", padx=4)
        self._file_count_label = tk.Label(self.content, text="", bg=self.c["bg"],
                                          fg=self.c["muted"], font=("Segoe UI", 9))
        self._file_count_label.pack(anchor="w", pady=17)
        self.card(self.content, "YOUR FILES STAY IN YOUR WORKSPACE",
                  "Imported files, extracted text and the local vector database are stored in this project folder.").pack(fill="x", pady=5)
        self.refresh_files()

    def _documents_page(self):
        self.title_block("Documents & images",
                         "Bring your files into one workspace and extract text. Classification is optional.")
        row = tk.Frame(self.content, bg=self.c["bg"])
        row.pack(fill="x", pady=(0, 12))
        self._button(row, "＋ Add files", self.add_files, True).pack(side="left", padx=(0, 8))
        self._button(row, "Process all", self.process_documents).pack(side="left", padx=4)
        self._button(row, "Open input folder", lambda: self.open_folder(self.input_dir)).pack(side="left", padx=4)
        self.files_tree = ttk.Treeview(self.content, columns=("type", "size"), show="tree headings", height=8)
        self.files_tree.heading("#0", text="FILE")
        self.files_tree.heading("type", text="TYPE")
        self.files_tree.heading("size", text="SIZE")
        self.files_tree.column("#0", width=480)
        self.files_tree.column("type", width=100)
        self.files_tree.column("size", width=100)
        self.files_tree.pack(fill="x", pady=5)
        self._section_label(self.content, "PROCESSING RESULTS")
        self.results = tk.Text(self.content, height=13, bg=self.c["panel"], fg=self.c["text"],
                               insertbackground=self.c["text"], relief="flat", wrap="word",
                               padx=14, pady=12, font=("Segoe UI", 9),
                               highlightthickness=1, highlightbackground=self.c["border"])
        self.results.pack(fill="both", expand=True)
        self.refresh_files()

    def _chat_page(self):
        self.title_block("Ask your documents",
                         "Answers use retrieved passages by default. Choose Explain when you want a deeper walkthrough.")
        actions = tk.Frame(self.content, bg=self.c["bg"])
        actions.pack(fill="x", pady=(0, 10))
        self._button(actions, "↻  Index / update knowledge", self.index_documents, True).pack(side="left")
        self.sources_button = self._button(actions, "⌕  View sources", self.show_sources)
        self.sources_button.pack(side="right")
        self.sources_button.config(state="normal" if self.latest_sources else "disabled")
        tk.Label(actions, text="  ·  Standard answers stay document-grounded",
                 bg=self.c["bg"], fg=self.c["muted"], font=("Segoe UI", 8)).pack(side="left", padx=8)
        self.chat_view = tk.Text(self.content, bg=self.c["panel"], fg=self.c["text"],
                                 insertbackground=self.c["text"], relief="flat", wrap="word",
                                 padx=16, pady=14, font=("Segoe UI", 10), state="disabled",
                                 highlightthickness=1, highlightbackground=self.c["border"])
        self.chat_view.pack(fill="both", expand=True, pady=(0, 11))
        self.chat_view.tag_configure("speaker", foreground=self.c["accent"],
                                     font=("Segoe UI", 9, "bold"), spacing1=8, spacing3=3)
        self.chat_view.tag_configure("answer", foreground=self.c["text"],
                                     font=("Segoe UI", 11), lmargin1=2, lmargin2=2, spacing3=7)
        self.chat_view.tag_configure("heading", foreground=self.c["accent"],
                                     font=("Segoe UI", 12, "bold"), spacing1=7, spacing3=3)
        self.chat_view.tag_configure("subheading", foreground=self.c["green"],
                                     font=("Segoe UI", 10, "bold"), spacing1=5, spacing3=2)
        self.chat_view.tag_configure("bullet", foreground=self.c["text"],
                                     font=("Segoe UI", 10), lmargin1=14, lmargin2=26)
        self.chat_view.tag_configure("evidence", foreground=self.c["muted"],
                                     font=("Consolas", 9), lmargin1=8, lmargin2=8)
        entry_row = tk.Frame(self.content, bg=self.c["bg"])
        entry_row.pack(fill="x")
        self.question_entry = tk.Entry(entry_row, bg=self.c["input"], fg=self.c["text"],
                                       insertbackground=self.c["text"], relief="flat",
                                       font=("Segoe UI", 10), highlightthickness=1,
                                       highlightbackground=self.c["border"])
        self.question_entry.pack(side="left", fill="x", expand=True, ipady=12, padx=(0, 8))
        if self.chat_draft:
            self.question_entry.insert(0, self.chat_draft)
        self.question_entry.bind("<Return>", lambda event: self.ask_question(False))
        self._button(entry_row, "Send", lambda: self.ask_question(False), True).pack(side="right", padx=(6, 0))
        self._button(entry_row, "Explain", lambda: self.ask_question(True)).pack(side="right")
        if not self.chat_messages:
            self.chat_append("DOCUMIND", "Add documents and select Index / update knowledge before asking questions. Answers prioritize relevant document evidence and clearly label general knowledge when no relevant passages are found. Explain separates document-based explanation from extra general context.")
        else:
            self._render_chat_history()

    def _render_chat_history(self):
        if not hasattr(self, "chat_view") or not self.chat_view.winfo_exists():
            return
        self.chat_view.config(state="normal")
        self.chat_view.delete("1.0", "end")
        for speaker, message in self.chat_messages:
            self._insert_chat_message(speaker, message)
        self.chat_view.see("end")
        self.chat_view.config(state="disabled")

    def _insert_chat_message(self, speaker, message):
        self.chat_view.insert("end", f"\n{speaker}\n", "speaker")
        if speaker == "RETRIEVED EVIDENCE":
            # Legacy transcript compatibility: old evidence entries are not
            # rendered as long side-by-side paragraphs in the new interface.
            self.chat_view.insert("end", "Sources are available using View sources.\n\n", "evidence")
            return
        if speaker.startswith("DOCUMIND"):
            for line in str(message).splitlines():
                stripped = line.strip()
                if not stripped:
                    self.chat_view.insert("end", "\n", "answer")
                elif stripped.endswith(":") or stripped.startswith("## "):
                    self.chat_view.insert("end", stripped.lstrip("# ") + "\n", "heading")
                elif stripped.startswith(("- ", "* ", "• ")):
                    self.chat_view.insert("end", "• " + stripped[2:] + "\n", "bullet")
                elif stripped.isupper() and len(stripped) < 70:
                    self.chat_view.insert("end", stripped + "\n", "subheading")
                else:
                    self.chat_view.insert("end", line + "\n", "answer")
            self.chat_view.insert("end", "\n")
        else:
            self.chat_view.insert("end", f"{message}\n\n", "answer")

    def _model_page(self):
        self.title_block("Document tools · Text classifier",
                         "Optional tool for sorting document text into your own categories. OCR and Ask documents work without training or using this classifier.")
        self.card(self.content, "WHEN IS THIS USEFUL?",
                  "Use classification when you manage many documents and want labels such as Education, Finance or Research. It is separate from OCR and RAG, and it is optional. The included training dataset is small, so treat predictions as experimental.").pack(fill="x", pady=(0, 10))
        self.card(self.content, "TRAINING DATA",
                  "Edit data/training/training_data.csv using the columns text,label. Add varied, representative examples for every category before relying on predictions.").pack(fill="x", pady=(0, 10))
        self._button(self.content, "Train / retrain classifier", self.train_model, True).pack(anchor="w", pady=5)
        self._button(self.content, "Open training folder", lambda: self.open_folder(project_path("data/training"))).pack(anchor="w", pady=5)
        self._section_label(self.content, "QUICK TEXT CLASSIFICATION")
        self.classify_entry = tk.Entry(self.content, bg=self.c["input"], fg=self.c["text"],
                                       insertbackground=self.c["text"], relief="flat",
                                       font=("Segoe UI", 10), highlightthickness=1,
                                       highlightbackground=self.c["border"])
        self.classify_entry.pack(fill="x", ipady=11)
        self._button(self.content, "Classify text", self.quick_classify, True).pack(anchor="w", pady=8)
        self.classify_output = tk.Text(self.content, height=9, bg=self.c["panel"], fg=self.c["text"],
                                       insertbackground=self.c["text"], relief="flat",
                                       wrap="word", padx=14, pady=12, font=("Consolas", 9))
        self.classify_output.pack(fill="both", expand=True)

    def add_files(self):
        filetypes = [("Supported documents and photos", "*.pdf *.docx *.txt *.md *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp"),
                     ("All files", "*.*")]
        paths = filedialog.askopenfilenames(title="Add documents or photos", filetypes=filetypes)
        if not paths:
            return
        added, skipped = [], []
        for raw in paths:
            source = Path(raw)
            if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
                skipped.append(source.name)
                continue
            target = self.input_dir / source.name
            if target.exists():
                base = f"{source.stem}_{source.stat().st_size}"
                target = self.input_dir / f"{base}{source.suffix}"
                duplicate_number = 2
                while target.exists():
                    target = self.input_dir / f"{base}_{duplicate_number}{source.suffix}"
                    duplicate_number += 1
            try:
                shutil.copy2(source, target)
                added.append(target)
            except Exception as exc:
                skipped.append(f"{source.name}: {exc}")
        self.refresh_files()
        message = f"Added {len(added)} file(s) to data/input."
        if skipped:
            message += "\nSkipped: " + "; ".join(skipped)
        self.set_status(message)
        if added:
            messagebox.showinfo("Files added", message)

    def refresh_files(self):
        files = sorted(p for p in self.input_dir.rglob("*")
                       if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS)
        if hasattr(self, "files_tree") and self.files_tree.winfo_exists():
            for item in self.files_tree.get_children():
                self.files_tree.delete(item)
            for path in files:
                self.files_tree.insert("", "end", text=str(path.relative_to(self.input_dir)),
                                       values=(path.suffix.upper().lstrip("."),
                                               f"{path.stat().st_size / 1024:.1f} KB"))
        if hasattr(self, "_file_count_label") and self._file_count_label.winfo_exists():
            self._file_count_label.config(text=f"{len(files)} supported file(s) in your workspace")

    def _run_background(self, label, func, callback):
        if self.job_running:
            messagebox.showinfo("Task in progress", "Please wait for the current task to finish before starting another one.")
            return
        self.job_running = True
        self.active_job_label = label
        self.set_status(label)
        self.status_label.config(text="● WORKING", fg=self.c["accent"])
        def worker():
            try:
                self.jobs.put(("success", callback, func()))
            except Exception as exc:
                self.jobs.put(("error", None, exc))
        thread = threading.Thread(
            target=worker,
            daemon=True,
            name="DocuMindWorker",
        )
        try:
            thread.start()
        except Exception as exc:
            self.job_running = False
            self.active_job_label = None
            self.status_label.config(text="? LOCAL WORKSPACE", fg=self.c["green"])
            self.set_status(f"Could not start background task: {exc}")
            messagebox.showerror("DocuMind AI", f"Could not start background task.\n\n{exc}")

    def _poll_jobs(self):
        try:
            while True:
                kind, callback, payload = self.jobs.get_nowait()
                self.active_job_label = None
                self.job_running = False
                self.status_label.config(text="● LOCAL WORKSPACE", fg=self.c["green"])
                if kind == "error":
                    self.set_status(f"Error: {payload}")
                    messagebox.showerror("DocuMind AI", str(payload))
                else:
                    try:
                        callback(payload)
                    except Exception as callback_error:
                        self.set_status(f"Display error: {callback_error}")
                        messagebox.showerror("DocuMind AI", f"The task finished, but its result could not be displayed.\n\n{callback_error}")
        except queue.Empty:
            pass
        self.after(120, self._poll_jobs)

    def process_documents(self):
        files = sorted(p for p in self.input_dir.rglob("*")
                       if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS)
        if not files:
            messagebox.showinfo("No documents", "Add at least one supported file or photo first.")
            return
        self._run_background("Extracting text from documents...",
                             lambda: process_files(files), self._process_done)

    def _process_done(self, summary):
        lines = [f"Processing complete | Successful: {summary['successful']} | Failed: {summary['failed']}",
                 f"Report: {summary['report']}", ""]
        for row in summary["results"]:
            probability = row["model_probability"] if row["model_probability"] != "" else "n/a"
            classification_note = f"  ({probability})" if probability != "n/a" else ""
            lines.append(f"{row['file']}  →  {row['category']}{classification_note}")
            lines.append("Extracted text preview: " + row["extracted_text"][:500].replace("\n", " ")
                         if row.get("extracted_text") else "Details: " + row["status"])
            lines.append("")
        if hasattr(self, "results") and self.results.winfo_exists():
            self.results.delete("1.0", "end")
            self.results.insert("1.0", "\n".join(lines))
        else:
            self.show_page("documents")
            self.results.insert("1.0", "\n".join(lines))
        self.set_status(f"Processing finished: {summary['successful']} successful, {summary['failed']} failed.")
        messagebox.showinfo("Processing complete",
                            f"Successful: {summary['successful']}\nFailed: {summary['failed']}\n\nReport saved to output/predictions.csv")

    def index_documents(self):
        try:
            from src.rag_engine import index_documents
        except ImportError as exc:
            messagebox.showerror("RAG dependencies missing",
                                 f"Install optional RAG packages using INSTALL_RAG.bat\n\n{exc}")
            return
        self._run_background("Indexing documents with local embeddings...",
                             index_documents, self._index_done)

    def _index_done(self, summary):
        details = "\n".join(summary.get("messages", []))
        details += f"\n\nFiles indexed: {summary.get('indexed_files', 0)}\nChunks added: {summary.get('chunks', 0)}"
        self.set_status("Knowledge indexing finished.")
        if hasattr(self, "chat_view") and self.chat_view.winfo_exists():
            self.chat_append("SYSTEM", details)
        messagebox.showinfo("Indexing complete", details[:1800] or "No indexing details returned.")

    def ask_question(self, explain=False):
        question = self.question_entry.get().strip()
        if not question:
            return
        self.question_entry.delete(0, "end")
        self.chat_draft = ""
        self.latest_sources = []
        if hasattr(self, "sources_button") and self.sources_button.winfo_exists():
            self.sources_button.config(state="disabled")
        mode = "EXPLAIN REQUEST" if explain else "QUESTION"
        self.chat_append("YOU", f"{mode}: {question}")
        def work():
            from src.rag_engine import answer_question
            try:
                return answer_question(question, explain=explain)
            except Exception as exc:
                return {
                    "answer": f"I couldn't generate an answer.\n\nDetails: {exc}",
                    "sources": [],
                    "mode": "explain" if explain else "grounded",
                }
        label = "Preparing a document-based explanation..." if explain else "Searching passages and preparing a grounded answer..."
        self._run_background(label, work, self._answer_done)

    def _answer_done(self, result):
        answer = (result.get("answer") or "").strip()
        if not answer:
            answer = "The AI returned an empty response. Check that the configured Ollama model is available, then try again."
        self.latest_sources = list(result.get("sources") or [])
        self.chat_append("DOCUMIND · EXPLANATION" if result.get("mode") == "explain" else "DOCUMIND",
                         answer)
        if hasattr(self, "sources_button") and self.sources_button.winfo_exists():
            self.sources_button.config(state="normal" if self.latest_sources else "disabled")
        if self.latest_sources:
            self.set_status(f"Response generated · {len(self.latest_sources)} supporting source(s) available.")
        else:
            self.set_status("Response generated · no supporting source passages were selected.")

    def show_sources(self):
        """Open source details on demand instead of appending full paragraphs to chat."""
        if not self.latest_sources:
            messagebox.showinfo("No sources", "No supporting source passages are available for the latest answer.")
            return
        window = tk.Toplevel(self)
        window.title("DocuMind AI | Answer sources")
        window.geometry("760x560")
        window.minsize(560, 380)
        window.configure(bg=self.c["bg"])
        header = tk.Frame(window, bg=self.c["bg"], padx=18, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="Sources used for the latest answer", bg=self.c["bg"],
                 fg=self.c["text"], font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(header, text="Check these excerpts against the original document.",
                 bg=self.c["bg"], fg=self.c["muted"], font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))
        body = tk.Frame(window, bg=self.c["panel"], padx=14, pady=12)
        body.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        view = tk.Text(body, bg=self.c["panel"], fg=self.c["text"], wrap="word",
                       relief="flat", padx=12, pady=10, font=("Segoe UI", 10))
        scroll = ttk.Scrollbar(body, orient="vertical", command=view.yview)
        view.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        view.pack(side="left", fill="both", expand=True)
        view.tag_configure("title", foreground=self.c["accent"], font=("Segoe UI", 10, "bold"), spacing1=8)
        view.tag_configure("meta", foreground=self.c["muted"], font=("Segoe UI", 8))
        view.tag_configure("excerpt", foreground=self.c["text"], font=("Segoe UI", 9), lmargin1=10, lmargin2=10, spacing3=10)
        for index, source in enumerate(self.latest_sources, start=1):
            view.insert("end", f"SOURCE {index}  ·  {source.get('source', 'Unknown document')}\n", "title")
            location = f"Chunk {source.get('chunk', '?')}"
            if source.get("page"):
                location += f"  ·  Page {source['page']}"
            view.insert("end", location + "\n", "meta")
            excerpt = str(source.get("excerpt") or source.get("text") or "").strip()
            view.insert("end", excerpt + "\n\n", "excerpt")
        view.config(state="disabled")

    def chat_append(self, speaker, text):
        # Keep conversation data independent of widgets, which are rebuilt on navigation/theme changes.
        self.chat_messages.append((str(speaker), str(text)))
        if not hasattr(self, "chat_view") or not self.chat_view.winfo_exists():
            return
        self.chat_view.config(state="normal")
        self._insert_chat_message(str(speaker), str(text))
        self.chat_view.see("end")
        self.chat_view.config(state="disabled")

    def train_model(self):
        def train():
            import io, contextlib
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                success = train_classifier()
            return success, stream.getvalue()
        self._run_background("Training and evaluating classifier...",
                             train, self._train_done)

    def _train_done(self, result):
        success, output = result
        self.set_status("Classifier training complete." if success else "Classifier training failed.")
        messagebox.showinfo("Classifier training",
                            output[-4000:] or ("Training successful." if success else "Training failed."))

    def quick_classify(self):
        text = self.classify_entry.get().strip()
        if not text:
            return
        self._run_background("Classifying text...", lambda: classify_text(text), self._classify_done)

    def _classify_done(self, result):
        lines = [f"Category: {result['category']}",
                 f"Top prediction: {result['predicted_category']}",
                 f"Top probability: {result['confidence']:.1%}", "", "Class probabilities:"]
        lines.extend(f"  {key}: {value:.1%}" for key, value in result["probabilities"].items())
        self.classify_output.delete("1.0", "end")
        self.classify_output.insert("1.0", "\n".join(lines))

    def open_folder(self, path):
        import os
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(str(path))

    def set_status(self, text):
        self.footer.config(text=text)


def launch_gui():
    app = DocuMindApp()
    app.mainloop()
