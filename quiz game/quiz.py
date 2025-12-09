"""
quiz_app.py
A complete Tkinter-based quiz game:
- multiple categories
- timed questions with progressbar
- login/signup
- per-user high scores saved to highscores.json
- admin panel to add/edit/delete questions persisted to questions.json
- answer review at the end
- simple sound effects (winsound on Windows, fallback beep otherwise)

Run: python quiz_app.py
"""

import json
import os
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

# Try sound (winsound on Windows) else fallback to system bell
try:
    import winsound

    def play_sound(kind):
        if kind == "correct":
            winsound.MessageBeep(winsound.MB_OK)
        elif kind == "wrong":
            winsound.MessageBeep(winsound.MB_ICONHAND)
        elif kind == "tick":
            winsound.Beep(1000, 50)
        else:
            winsound.MessageBeep()
except Exception:
    def play_sound(kind):
        # very simple fallback
        print("\a", end="", flush=True)


# ---- File paths ----
QUESTIONS_FILE = "questions.json"
USERS_FILE = "users.json"
HIGHSCORES_FILE = "highscores.json"


# ---- Default data to create on first run ----
DEFAULT_QUESTIONS = {
    "General Knowledge": [
        {
            "question": "Who is known as the Father of Computers?",
            "options": ["Isaac Newton", "Charles Babbage", "Albert Einstein", "Michael Faraday"],
            "answer": 1
        },
        {
            "question": "What is the capital of Japan?",
            "options": ["Beijing", "Seoul", "Tokyo", "Bangkok"],
            "answer": 2
        }
    ],
    "Science": [
        {
            "question": "What planet is known as the Red Planet?",
            "options": ["Earth", "Mars", "Venus", "Jupiter"],
            "answer": 1
        },
        {
            "question": "What gas do plants absorb?",
            "options": ["Oxygen", "Nitrogen", "Carbon Dioxide", "Hydrogen"],
            "answer": 2
        }
    ],
    "Math": [
        {
            "question": "What is 12 * 8?",
            "options": ["96", "88", "108", "86"],
            "answer": 0
        }
    ]
}

DEFAULT_USERS = {
    # username: password (plaintext for demo — for real apps, hash!)
    "admin": "admin"
}

DEFAULT_HIGHSCORES = {
    # username: [ { "score": int, "category": str, "date": str } ]
}


# ---- Utilities for file I/O ----
def ensure_files_exist():
    if not os.path.exists(QUESTIONS_FILE):
        with open(QUESTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_QUESTIONS, f, indent=2, ensure_ascii=False)
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_USERS, f, indent=2)
    if not os.path.exists(HIGHSCORES_FILE):
        with open(HIGHSCORES_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_HIGHSCORES, f, indent=2)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ---- App state ----
ensure_files_exist()
QUESTIONS = load_json(QUESTIONS_FILE)
USERS = load_json(USERS_FILE)
HIGHSCORES = load_json(HIGHSCORES_FILE)


class QuizApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Quiz Game")
        self.geometry("820x540")
        self.resizable(False, False)

        # runtime state
        self.current_user = None
        self.current_category = tk.StringVar()
        self.question_index = 0
        self.score = 0
        self.timer_seconds = tk.IntVar(value=15)  # default timer per question
        self.countdown_thread = None
        self.timer_stop = threading.Event()
        self.current_quiz_questions = []
        self.selected_option = tk.IntVar(value=-1)
        self.answer_review = []  # list of dicts {question, chosen, correct_index, options}
        self.progress_value = tk.DoubleVar(value=0.0)

        # Build UI frames
        self._build_login_frame()

    # -------------------------
    # ---- Login / Signup -----
    # -------------------------
    def _build_login_frame(self):
        self.clear_frames()
        frame = ttk.Frame(self, padding=20)
        frame.pack(expand=True, fill="both")

        ttk.Label(frame, text="Welcome to Python Quiz Game", font=("Helvetica", 20)).pack(pady=10)
        ttk.Label(frame, text="Login or Create an Account to begin", font=("Helvetica", 11)).pack(pady=6)

        form = ttk.Frame(frame)
        form.pack(pady=12)

        ttk.Label(form, text="Username").grid(row=0, column=0, sticky="w")
        username_entry = ttk.Entry(form)
        username_entry.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(form, text="Password").grid(row=1, column=0, sticky="w")
        password_entry = ttk.Entry(form, show="*")
        password_entry.grid(row=1, column=1, padx=6, pady=4)

        def do_login():
            uname = username_entry.get().strip()
            pwd = password_entry.get().strip()
            if not uname or not pwd:
                messagebox.showwarning("Missing", "Please enter username and password.")
                return
            global USERS
            USERS = load_json(USERS_FILE)
            if uname in USERS and USERS[uname] == pwd:
                self.current_user = uname
                self._build_main_menu()
            else:
                messagebox.showerror("Login Failed", "Incorrect username or password.")

        def do_signup():
            uname = username_entry.get().strip()
            pwd = password_entry.get().strip()
            if not uname or not pwd:
                messagebox.showwarning("Missing", "Please enter username and password.")
                return
            global USERS
            USERS = load_json(USERS_FILE)
            if uname in USERS:
                messagebox.showerror("User Exists", "That username already exists.")
                return
            USERS[uname] = pwd
            save_json(USERS_FILE, USERS)
            messagebox.showinfo("Success", f"Account created. You can now login as '{uname}'.")

        btns = ttk.Frame(frame)
        btns.pack(pady=8)
        ttk.Button(btns, text="Login", command=do_login).grid(row=0, column=0, padx=6)
        ttk.Button(btns, text="Signup", command=do_signup).grid(row=0, column=1, padx=6)
        ttk.Button(btns, text="Quit", command=self.quit).grid(row=0, column=2, padx=6)

    # -------------------------
    # ---- Main Menu ----------
    # -------------------------
    def _build_main_menu(self):
        self.clear_frames()
        top = ttk.Frame(self, padding=12)
        top.pack(side="top", fill="x")
        ttk.Label(top, text=f"Logged in as: {self.current_user}", font=("Helvetica", 10)).pack(side="left")
        ttk.Button(top, text="Logout", command=self.logout).pack(side="right", padx=6)
        ttk.Button(top, text="Admin Panel", command=self.open_admin_panel).pack(side="right", padx=6)

        # center content
        frame = ttk.Frame(self, padding=20)
        frame.pack(expand=True, fill="both")

        ttk.Label(frame, text="Choose a Category", font=("Helvetica", 18)).pack(pady=8)

        # categories dropdown
        categories = list(QUESTIONS.keys())
        cat_combo = ttk.Combobox(frame, values=categories, textvariable=self.current_category, state="readonly")
        if categories:
            cat_combo.current(0)
            self.current_category.set(categories[0])
        cat_combo.pack(pady=10)

        # timer selector
        timer_frame = ttk.Frame(frame)
        timer_frame.pack(pady=6)
        ttk.Label(timer_frame, text="Time per question (seconds):").grid(row=0, column=0, padx=4)
        timer_spin = ttk.Spinbox(timer_frame, from_=5, to=60, textvariable=self.timer_seconds, width=5)
        timer_spin.grid(row=0, column=1, padx=4)

        # start button
        ttk.Button(frame, text="Start Quiz", command=self.start_quiz).pack(pady=12)

        # show high scores
        ttk.Label(frame, text="High Scores", font=("Helvetica", 14)).pack(pady=(18, 6))
        hs_list = tk.Listbox(frame, height=6, width=60)
        hs_list.pack()
        self._populate_highscores(hs_list)

    def _populate_highscores(self, lb):
        lb.delete(0, tk.END)
        try:
            highs = load_json(HIGHSCORES_FILE)
        except Exception:
            highs = {}
        # show top 10 globally sorted by score
        entries = []
        for user, recs in highs.items():
            for r in recs:
                entries.append((r.get("score", 0), r.get("category", ""), user, r.get("date", "")))
        entries.sort(key=lambda x: x[0], reverse=True)
        for sc, cat, user, date in entries[:10]:
            lb.insert(tk.END, f"{user} — {sc} pts — {cat} — {date}")

    def logout(self):
        self.current_user = None
        self._build_login_frame()

    # -------------------------
    # ---- Quiz Flow ----------
    # -------------------------
    def start_quiz(self):
        cat = self.current_category.get()
        if not cat:
            messagebox.showwarning("Select Category", "Please select a category to start.")
            return
        global QUESTIONS
        QUESTIONS = load_json(QUESTIONS_FILE)
        if cat not in QUESTIONS or not QUESTIONS[cat]:
            messagebox.showerror("No Questions", "This category has no questions. Add some in Admin Panel.")
            return

        # prepare quiz
        self.current_quiz_questions = QUESTIONS[cat].copy()
        self.question_index = 0
        self.score = 0
        self.answer_review = []
        self._build_quiz_frame()

    def _build_quiz_frame(self):
        self.clear_frames()
        self.timer_stop.clear()

        top = ttk.Frame(self, padding=8)
        top.pack(side="top", fill="x")
        ttk.Button(top, text="Back", command=self._build_main_menu).pack(side="left", padx=8)
        ttk.Label(top, text=f"User: {self.current_user}").pack(side="left", padx=6)
        ttk.Label(top, text=f"Category: {self.current_category.get()}").pack(side="left", padx=6)
        ttk.Label(top, text=f"Score: {self.score}").pack(side="right", padx=8)

        # question frame
        self.q_frame = ttk.Frame(self, padding=20)
        self.q_frame.pack(expand=True, fill="both")

        # progress bar
        pb_frame = ttk.Frame(self.q_frame)
        pb_frame.pack(fill="x", pady=(0, 10))
        self.progress = ttk.Progressbar(pb_frame, variable=self.progress_value, maximum=100)
        self.progress.pack(fill="x")

        self.question_label = ttk.Label(self.q_frame, text="", wraplength=760, font=("Helvetica", 14))
        self.question_label.pack(pady=12)

        self.option_vars = []
        self.radio_vars_frame = ttk.Frame(self.q_frame)
        self.radio_vars_frame.pack(pady=6)

        for i in range(4):
            r = ttk.Radiobutton(self.radio_vars_frame, text="", variable=self.selected_option, value=i)
            r.pack(anchor="w", pady=3)
            self.option_vars.append(r)

        control_frame = ttk.Frame(self.q_frame)
        control_frame.pack(pady=14)
        ttk.Button(control_frame, text="Submit Answer", command=self.submit_answer).grid(row=0, column=0, padx=6)
        ttk.Button(control_frame, text="Skip", command=self.skip_question).grid(row=0, column=1, padx=6)

        # time remaining label
        self.time_label = ttk.Label(self.q_frame, text="")
        self.time_label.pack()

        # start first question
        self._show_question()

    def _show_question(self):
        if self.question_index >= len(self.current_quiz_questions):
            self._end_quiz()
            return

        q = self.current_quiz_questions[self.question_index]
        self.question_label.config(text=f"Q{self.question_index + 1}. {q['question']}")
        opts = q["options"]
        # ensure there are 4 options by padding if necessary
        for i in range(4):
            if i < len(opts):
                self.option_vars[i].config(text=f"{i + 1}. {opts[i]}", value=i)
                self.option_vars[i].pack(anchor="w", pady=3)
            else:
                self.option_vars[i].pack_forget()

        self.selected_option.set(-1)
        # reset progressbar
        self.progress_value.set(0.0)
        # start timer thread to update progressbar and countdown
        self._start_countdown(self.timer_seconds.get())

    def _start_countdown(self, seconds):
        # stop previous if any
        self.timer_stop.set()
        self.timer_stop = threading.Event()

        def run_timer():
            start = time.time()
            total = seconds
            while not self.timer_stop.is_set():
                elapsed = time.time() - start
                remaining = total - elapsed
                if remaining <= 0:
                    self.time_label.config(text="Time left: 0s")
                    self.progress_value.set(100)
                    # Time expired
                    play_sound("tick")
                    self.after(200, lambda: self._time_expired())
                    return
                pct = (elapsed / total) * 100
                self.progress_value.set(min(100, pct))
                self.time_label.config(text=f"Time left: {int(remaining)}s")
                # small tick sound (optional)
                # play_sound("tick")
                time.sleep(0.2)

        self.countdown_thread = threading.Thread(target=run_timer, daemon=True)
        self.countdown_thread.start()

    def _time_expired(self):
        # record as no answer and move on
        q = self.current_quiz_questions[self.question_index]
        self.answer_review.append({
            "question": q["question"],
            "chosen": None,
            "correct_index": q["answer"],
            "options": q["options"]
        })
        messagebox.showinfo("Time's up", "Time for this question expired.")
        self.question_index += 1
        self._show_question()

    def submit_answer(self):
        sel = self.selected_option.get()
        if sel == -1:
            messagebox.showwarning("No selection", "Please select an option or skip.")
            return
        q = self.current_quiz_questions[self.question_index]
        correct = q["answer"]
        chosen_text = q["options"][sel] if 0 <= sel < len(q["options"]) else None
        is_correct = (sel == correct)
        if is_correct:
            self.score += 1
            play_sound("correct")
            messagebox.showinfo("Correct", "Correct answer!")
        else:
            play_sound("wrong")
            messagebox.showinfo("Incorrect", f"Wrong! Correct answer: {q['options'][correct]}")
        # stop timer for this question
        self.timer_stop.set()
        self.answer_review.append({
            "question": q["question"],
            "chosen": sel,
            "correct_index": correct,
            "options": q["options"]
        })
        self.question_index += 1
        self._show_question()

    def skip_question(self):
        if messagebox.askyesno("Skip", "Skip this question?"):
            # record as skipped (chosen None)
            q = self.current_quiz_questions[self.question_index]
            self.answer_review.append({
                "question": q["question"],
                "chosen": None,
                "correct_index": q["answer"],
                "options": q["options"]
            })
            self.timer_stop.set()
            self.question_index += 1
            self._show_question()

    # -------------------------
    # ---- End of Quiz -------
    # -------------------------
    def _end_quiz(self):
        self.timer_stop.set()
        total = len(self.current_quiz_questions)
        # show results in a new frame
        self.clear_frames()
        frame = ttk.Frame(self, padding=20)
        frame.pack(expand=True, fill="both")

        ttk.Label(frame, text="Quiz Completed!", font=("Helvetica", 18)).pack(pady=6)
        ttk.Label(frame, text=f"Score: {self.score} / {total}", font=("Helvetica", 14)).pack(pady=6)

        # save high score
        self._save_highscore(self.current_user, self.score, self.current_category.get())

        # review area
        review_box = tk.Text(frame, width=95, height=18, wrap="word")
        review_box.pack(pady=8)
        for i, r in enumerate(self.answer_review, start=1):
            chosen = "Skipped" if r["chosen"] is None else r["options"][r["chosen"]]
            correct = r["options"][r["correct_index"]]
            status = "Correct" if r["chosen"] == r["correct_index"] else "Wrong"
            review_box.insert(tk.END, f"{i}. {r['question']}\n   Your answer: {chosen}\n   Correct: {correct}\n   Result: {status}\n\n")

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=6)
        ttk.Button(btn_frame, text="Main Menu", command=self._build_main_menu).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Export Review", command=self._export_review).grid(row=0, column=1, padx=6)

    def _save_highscore(self, user, score, category):
        try:
            highs = load_json(HIGHSCORES_FILE)
        except Exception:
            highs = {}
        import datetime
        rec = {"score": score, "category": category, "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
        highs.setdefault(user, []).append(rec)
        save_json(HIGHSCORES_FILE, highs)

    def _export_review(self):
        # export the latest review to a text file
        if not self.answer_review:
            messagebox.showinfo("Nothing", "No review to export.")
            return
        fname = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if not fname:
            return
        with open(fname, "w", encoding="utf-8") as f:
            f.write(f"Quiz Review — user: {self.current_user}\n")
            f.write(f"Category: {self.current_category.get()}\n\n")
            for i, r in enumerate(self.answer_review, start=1):
                chosen = "Skipped" if r["chosen"] is None else r["options"][r["chosen"]]
                correct = r["options"][r["correct_index"]]
                status = "Correct" if r["chosen"] == r["correct_index"] else "Wrong"
                f.write(f"{i}. {r['question']}\n")
                f.write(f"   Your answer: {chosen}\n")
                f.write(f"   Correct: {correct}\n")
                f.write(f"   Result: {status}\n\n")
        messagebox.showinfo("Saved", f"Review exported to:\n{fname}")

    # -------------------------
    # ---- Admin Panel -------
    # -------------------------
    def open_admin_panel(self):
        # require admin password by default: the 'admin' user exists with password 'admin' in default data
        # But also allow logged-in user 'admin' to go in directly
        if self.current_user != "admin":
            if not messagebox.askyesno("Admin", "Admin access required. Continue to authenticate?"):
                return
            # prompt for admin credentials
            a_user = simpledialog.askstring("Admin user", "Enter admin username:", parent=self)
            if a_user is None:
                return
            a_pass = simpledialog.askstring("Admin pass", "Enter admin password:", show="*", parent=self)
            if a_user not in USERS or USERS.get(a_user) != a_pass:
                messagebox.showerror("Denied", "Invalid admin credentials.")
                return

        # open admin window
        admin_win = tk.Toplevel(self)
        admin_win.title("Admin Panel")
        admin_win.geometry("760x520")

        # left: categories and question list
        left = ttk.Frame(admin_win, padding=8)
        left.pack(side="left", fill="y")

        ttk.Label(left, text="Categories").pack()
        cat_list = tk.Listbox(left, height=12, width=25)
        cat_list.pack(padx=6, pady=6)

        for c in QUESTIONS.keys():
            cat_list.insert(tk.END, c)

        def on_cat_select(evt=None):
            sel = cat_list.curselection()
            if not sel:
                return
            cat = cat_list.get(sel[0])
            q_list.delete(0, tk.END)
            for qi, q in enumerate(QUESTIONS.get(cat, [])):
                q_list.insert(tk.END, f"{qi + 1}. {q['question'][:50]}...")

        ttk.Button(left, text="Add Category", command=lambda: self._admin_add_category(cat_list)).pack(fill="x", padx=6)
        ttk.Button(left, text="Delete Category", command=lambda: self._admin_delete_category(cat_list, on_cat_select)).pack(fill="x", padx=6, pady=4)

        # center: questions
        center = ttk.Frame(admin_win, padding=8)
        center.pack(side="left", fill="both", expand=True)

        ttk.Label(center, text="Questions").pack()
        q_list = tk.Listbox(center, height=18)
        q_list.pack(fill="both", expand=True, padx=6, pady=6)

        def on_q_select(evt=None):
            sel = q_list.curselection()
            if not sel:
                return
            ci = cat_list.curselection()
            if not ci:
                return
            cat = cat_list.get(ci[0])
            idx = sel[0]
            q = QUESTIONS[cat][idx]
            # show editor dialog
            self._admin_edit_question(cat, idx, on_cat_select, q_list)

        q_list.bind("<Double-1>", on_q_select)

        btn_frame = ttk.Frame(center)
        btn_frame.pack()
        ttk.Button(btn_frame, text="Add Question", command=lambda: self._admin_add_question(cat_list, on_cat_select)).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Delete Question", command=lambda: self._admin_delete_question(cat_list, q_list, on_cat_select)).grid(row=0, column=1, padx=6)
        ttk.Button(btn_frame, text="Import Questions (JSON)", command=lambda: self._admin_import_questions(cat_list, on_cat_select)).grid(row=0, column=2, padx=6)

        # right: save / close
        right = ttk.Frame(admin_win, padding=8)
        right.pack(side="right", fill="y")
        ttk.Button(right, text="Save", command=self._admin_save_and_reload).pack(pady=6)
        ttk.Button(right, text="Close", command=admin_win.destroy).pack(pady=6)

        # when category selection changes, update questions list
        cat_list.bind("<<ListboxSelect>>", lambda e: on_cat_select())
        # preselect first category
        if QUESTIONS:
            cat_list.selection_set(0)
            on_cat_select()

    def _admin_add_category(self, cat_list):
        name = simpledialog.askstring("New Category", "Enter category name:", parent=self)
        if not name:
            return
        if name in QUESTIONS:
            messagebox.showerror("Exists", "Category already exists.")
            return
        QUESTIONS[name] = []
        save_json(QUESTIONS_FILE, QUESTIONS)
        cat_list.insert(tk.END, name)

    def _admin_delete_category(self, cat_list, refresh_fn):
        sel = cat_list.curselection()
        if not sel:
            messagebox.showwarning("Select", "Select a category to delete.")
            return
        name = cat_list.get(sel[0])
        if messagebox.askyesno("Confirm", f"Delete category '{name}' and all its questions?"):
            QUESTIONS.pop(name, None)
            save_json(QUESTIONS_FILE, QUESTIONS)
            cat_list.delete(sel[0])
            refresh_fn()

    def _admin_add_question(self, cat_list, refresh_fn):
        sel = cat_list.curselection()
        if not sel:
            messagebox.showwarning("Select", "Select a category to add a question to.")
            return
        cat = cat_list.get(sel[0])
        # ask for question data
        qtext = simpledialog.askstring("Question", "Enter question text:", parent=self)
        if not qtext:
            return
        opts = []
        for i in range(4):
            opt = simpledialog.askstring("Option", f"Enter option {i+1}:", parent=self)
            if not opt:
                opt = f"Option {i+1}"
            opts.append(opt)
        correct = simpledialog.askinteger("Answer", "Index (1-4) of correct option:", minvalue=1, maxvalue=4, parent=self)
        if correct is None:
            return
        QUESTIONS.setdefault(cat, []).append({
            "question": qtext,
            "options": opts,
            "answer": correct - 1
        })
        save_json(QUESTIONS_FILE, QUESTIONS)
        refresh_fn()

    def _admin_delete_question(self, cat_list, q_list, refresh_fn):
        ci = cat_list.curselection()
        qi = q_list.curselection()
        if not ci or not qi:
            messagebox.showwarning("Select", "Select category and question to delete.")
            return
        cat = cat_list.get(ci[0])
        idx = qi[0]
        if messagebox.askyesno("Confirm", f"Delete question #{idx+1} from '{cat}'?"):
            try:
                QUESTIONS[cat].pop(idx)
                save_json(QUESTIONS_FILE, QUESTIONS)
                refresh_fn()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def _admin_edit_question(self, cat, idx, refresh_fn, q):
        # open edit dialog (simple)
        edit_win = tk.Toplevel(self)
        edit_win.title("Edit Question")
        edit_win.geometry("520x380")

        ttk.Label(edit_win, text="Question").pack()
        qtxt = tk.Text(edit_win, height=3, wrap="word")
        qtxt.pack(fill="x", padx=6)
        qtxt.insert("1.0", q["question"])

        opt_vars = []
        for i in range(4):
            ttk.Label(edit_win, text=f"Option {i+1}").pack()
            v = ttk.Entry(edit_win)
            v.pack(fill="x", padx=6, pady=2)
            if i < len(q["options"]):
                v.insert(0, q["options"][i])
            opt_vars.append(v)

        ttk.Label(edit_win, text="Correct Option (1-4)").pack(pady=4)
        corr = ttk.Spinbox(edit_win, from_=1, to=4, width=5)
        corr.pack()

        corr.set(q["answer"] + 1)

        def save_edit():
            newq = qtxt.get("1.0", tk.END).strip()
            newopts = [v.get().strip() or f"Option {i+1}" for i, v in enumerate(opt_vars)]
            newcorr = int(corr.get()) - 1
            QUESTIONS[cat][idx] = {"question": newq, "options": newopts, "answer": newcorr}
            save_json(QUESTIONS_FILE, QUESTIONS)
            messagebox.showinfo("Saved", "Question updated.")
            edit_win.destroy()
            refresh_fn()

        ttk.Button(edit_win, text="Save", command=save_edit).pack(pady=8)

    def _admin_save_and_reload(self):
        save_json(QUESTIONS_FILE, QUESTIONS)
        messagebox.showinfo("Saved", "Questions saved.")

    def _admin_import_questions(self, cat_list, refresh_fn):
        fname = filedialog.askopenfilename(title="Select JSON file", filetypes=[("JSON files", "*.json")])
        if not fname:
            return
        try:
            with open(fname, "r", encoding="utf-8") as f:
                data = json.load(f)
            # simple merge: top-level keys become categories
            for k, v in data.items():
                QUESTIONS.setdefault(k, []).extend(v if isinstance(v, list) else [])
            save_json(QUESTIONS_FILE, QUESTIONS)
            messagebox.showinfo("Imported", "Questions imported and merged.")
            refresh_fn()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to import: {e}")

    # -------------------------
    # ---- helpers -----------
    # -------------------------
    def clear_frames(self):
        for w in self.winfo_children():
            w.destroy()


if __name__ == "__main__":
    app = QuizApp()
    app.mainloop()
