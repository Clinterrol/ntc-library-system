"""Tkinter administrative dashboard for the Library system.

Run the Django server first (python manage.py runserver), then:
    python tkinter_dashboard/app.py
"""
import tkinter as tk
from tkinter import messagebox, ttk

from api_client import ApiClient, ApiError


def make_tree(parent, columns, widths=None):
    """Treeview + vertical scrollbar. columns = [(key, heading, width), ...]"""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", selectmode="browse")
    for key, heading, width in columns:
        tree.heading(key, text=heading)
        tree.column(key, width=width, anchor="w")
    bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    tree.pack(side="left", fill="both", expand=True)
    bar.pack(side="right", fill="y")
    return frame, tree


def fill(tree, rows):
    tree.delete(*tree.get_children())
    for iid, values in rows:
        tree.insert("", "end", iid=str(iid), values=values)


class DashboardTab(ttk.Frame):
    LABELS = [("titles", "Book titles"), ("copies_available", "Copies on shelf"), ("members", "Members"),
              ("active_loans", "Active loans"), ("overdue_loans", "Overdue loans")]

    def __init__(self, parent, api):
        super().__init__(parent, padding=20)
        self.api, self.values = api, {}
        for i, (key, label) in enumerate(self.LABELS):
            box = ttk.LabelFrame(self, text=label, padding=15)
            box.grid(row=0, column=i, padx=8, sticky="nsew")
            self.values[key] = ttk.Label(box, text="-", font=("Segoe UI", 24, "bold"))
            self.values[key].pack()
            self.columnconfigure(i, weight=1)
        ttk.Button(self, text="Refresh", command=self.refresh).grid(row=1, column=0, pady=20, sticky="w")

    def refresh(self):
        data = self.api.stats()
        for key, _ in self.LABELS:
            self.values[key].config(text=str(data[key]))


class BooksTab(ttk.Frame):
    def __init__(self, parent, api):
        super().__init__(parent, padding=10)
        self.api, self.categories, self.all_books = api, {}, []

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Search:").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.show())
        ttk.Entry(top, textvariable=self.search, width=30).pack(side="left", padx=6)

        cols = [("title", "Title", 220), ("author", "Author", 150), ("isbn", "ISBN", 110),
                ("category", "Category", 100), ("avail", "Available", 70), ("total", "Total", 50)]
        frame, self.tree = make_tree(self, cols)
        frame.pack(fill="both", expand=True, pady=8)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        form = ttk.LabelFrame(self, text="Book details", padding=10)
        form.pack(fill="x")
        self.vars = {k: tk.StringVar() for k in ("title", "author", "isbn", "category", "copies")}
        for i, (key, label) in enumerate([("title", "Title"), ("author", "Author"), ("isbn", "ISBN"),
                                          ("category", "Category"), ("copies", "Copies")]):
            ttk.Label(form, text=label).grid(row=i // 3, column=(i % 3) * 2, sticky="e", padx=4, pady=3)
            if key == "category":
                self.cat_box = ttk.Combobox(form, textvariable=self.vars[key], state="readonly", width=18)
                self.cat_box.grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="w")
            else:
                ttk.Entry(form, textvariable=self.vars[key], width=22).grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="w")
        buttons = ttk.Frame(form)
        buttons.grid(row=2, column=0, columnspan=6, pady=(8, 0), sticky="w")
        ttk.Button(buttons, text="Add new", command=self.add).pack(side="left", padx=3)
        ttk.Button(buttons, text="Update selected", command=self.update).pack(side="left", padx=3)
        ttk.Button(buttons, text="Delete selected", command=self.delete).pack(side="left", padx=3)
        ttk.Button(buttons, text="Clear", command=self.clear).pack(side="left", padx=3)

    def refresh(self):
        cats = self.api.categories()
        self.categories = {c["name"]: c["id"] for c in cats}
        self.cat_box["values"] = list(self.categories)
        self.all_books = self.api.books()
        self.show()

    def show(self):
        term = self.search.get().lower().strip()
        rows = [(b["id"], (b["title"], b["author"], b["isbn"], b["category"], b["copies_available"], b["copies_total"]))
                for b in self.all_books
                if term in b["title"].lower() or term in b["author"].lower() or term in b["isbn"]]
        fill(self.tree, rows)

    def selected_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def on_select(self, _event=None):
        book_id = self.selected_id()
        book = next((b for b in self.all_books if b["id"] == book_id), None)
        if book:
            self.vars["title"].set(book["title"])
            self.vars["author"].set(book["author"])
            self.vars["isbn"].set(book["isbn"])
            self.vars["category"].set(book["category"])
            self.vars["copies"].set(str(book["copies_total"]))

    def payload(self):
        cat_id = self.categories.get(self.vars["category"].get())
        return {"title": self.vars["title"].get(), "author": self.vars["author"].get(),
                "isbn": self.vars["isbn"].get(), "category_id": cat_id,
                "copies_total": self.vars["copies"].get()}

    def add(self):
        try:
            self.api.add_book(self.payload())
        except ApiError as e:
            return messagebox.showerror("Cannot add book", str(e))
        self.clear()
        self.refresh()

    def update(self):
        book_id = self.selected_id()
        if book_id is None:
            return messagebox.showinfo("Select a book", "Click a book in the table first.")
        try:
            self.api.update_book(book_id, self.payload())
        except ApiError as e:
            return messagebox.showerror("Cannot update book", str(e))
        self.refresh()

    def delete(self):
        book_id = self.selected_id()
        if book_id is None:
            return messagebox.showinfo("Select a book", "Click a book in the table first.")
        if not messagebox.askyesno("Delete book", "Delete the selected book?"):
            return
        try:
            self.api.delete_book(book_id)
        except ApiError as e:
            return messagebox.showerror("Cannot delete book", str(e))
        self.clear()
        self.refresh()

    def clear(self):
        for v in self.vars.values():
            v.set("")
        self.tree.selection_remove(self.tree.selection())


class LoansTab(ttk.Frame):
    def __init__(self, parent, api):
        super().__init__(parent, padding=10)
        self.api, self.book_ids = api, {}

        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="Show:").pack(side="left")
        self.status = tk.StringVar(value="active")
        box = ttk.Combobox(top, textvariable=self.status, state="readonly", width=10,
                           values=["active", "overdue", "returned", "all"])
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Button(top, text="Return selected", command=self.return_selected).pack(side="right")

        cols = [("book", "Book", 220), ("member", "Member", 170), ("sid", "Student ID", 90),
                ("borrowed", "Borrowed", 90), ("due", "Due", 90), ("returned", "Returned", 90), ("status", "Status", 70)]
        frame, self.tree = make_tree(self, cols)
        frame.pack(fill="both", expand=True, pady=8)
        self.tree.tag_configure("overdue", foreground="#b91c1c")

        form = ttk.LabelFrame(self, text="Issue a book", padding=10)
        form.pack(fill="x")
        ttk.Label(form, text="Student ID").grid(row=0, column=0, padx=4)
        self.student = tk.StringVar()
        ttk.Entry(form, textvariable=self.student, width=16).grid(row=0, column=1)
        ttk.Label(form, text="Book").grid(row=0, column=2, padx=4)
        self.book = tk.StringVar()
        self.book_box = ttk.Combobox(form, textvariable=self.book, state="readonly", width=40)
        self.book_box.grid(row=0, column=3)
        ttk.Button(form, text="Issue", command=self.issue).grid(row=0, column=4, padx=8)

    def refresh(self):
        loans = self.api.loans(self.status.get())
        self.tree.delete(*self.tree.get_children())
        for l in loans:
            tag = ("overdue",) if l["status"] == "overdue" else ()
            self.tree.insert("", "end", iid=str(l["id"]), tags=tag,
                             values=(l["book"], l["member"], l["student_id"], l["borrowed_at"],
                                     l["due_date"], l["returned_at"], l["status"]))
        available = [b for b in self.api.books() if b["copies_available"] > 0]
        self.book_ids = {f'{b["title"]} ({b["copies_available"]} left)': b["id"] for b in available}
        self.book_box["values"] = list(self.book_ids)

    def issue(self):
        book_id = self.book_ids.get(self.book.get())
        if not self.student.get().strip() or book_id is None:
            return messagebox.showinfo("Missing info", "Enter a student ID and choose a book.")
        try:
            loan = self.api.issue_loan(book_id, self.student.get())
        except ApiError as e:
            return messagebox.showerror("Cannot issue book", str(e))
        messagebox.showinfo("Issued", f'Due back on {loan["due_date"]}.')
        self.student.set("")
        self.book.set("")
        self.refresh()

    def return_selected(self):
        sel = self.tree.selection()
        if not sel:
            return messagebox.showinfo("Select a loan", "Click a loan in the table first.")
        try:
            self.api.return_loan(int(sel[0]))
        except ApiError as e:
            return messagebox.showerror("Cannot return book", str(e))
        self.refresh()


class MembersTab(ttk.Frame):
    def __init__(self, parent, api):
        super().__init__(parent, padding=10)
        self.api = api
        cols = [("sid", "Student ID", 110), ("name", "Name", 200), ("user", "Username", 130),
                ("phone", "Phone", 110), ("loans", "Active loans", 90)]
        frame, self.tree = make_tree(self, cols)
        frame.pack(fill="both", expand=True)

    def refresh(self):
        fill(self.tree, [(m["id"], (m["student_id"], m["name"], m["username"], m["phone"], m["active_loans"]))
                         for m in self.api.members()])


class MainWindow(ttk.Frame):
    def __init__(self, root, api, username):
        super().__init__(root)
        self.pack(fill="both", expand=True)
        ttk.Label(self, text=f"Library Admin Dashboard  |  signed in as {username}",
                  font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=10, pady=8)
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.tabs = {"Dashboard": DashboardTab(self.notebook, api), "Books": BooksTab(self.notebook, api),
                     "Loans": LoansTab(self.notebook, api), "Members": MembersTab(self.notebook, api)}
        for name, tab in self.tabs.items():
            self.notebook.add(tab, text=name)
        self.notebook.bind("<<NotebookTabChanged>>", lambda _e: self.refresh_current())
        self.refresh_current()

    def refresh_current(self):
        tab = self.tabs[self.notebook.tab(self.notebook.select(), "text")]
        try:
            tab.refresh()
        except ApiError as e:
            messagebox.showerror("Server error", str(e))


class LoginWindow(ttk.Frame):
    def __init__(self, root, api, on_success):
        super().__init__(root, padding=30)
        self.pack()
        self.api, self.on_success = api, on_success
        ttk.Label(self, text="Library Admin Login", font=("Segoe UI", 14, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 15))
        self.user, self.pw = tk.StringVar(), tk.StringVar()
        ttk.Label(self, text="Username").grid(row=1, column=0, sticky="e", pady=4)
        entry = ttk.Entry(self, textvariable=self.user, width=24)
        entry.grid(row=1, column=1, pady=4)
        ttk.Label(self, text="Password").grid(row=2, column=0, sticky="e", pady=4)
        pw_entry = ttk.Entry(self, textvariable=self.pw, show="*", width=24)
        pw_entry.grid(row=2, column=1, pady=4)
        pw_entry.bind("<Return>", lambda _e: self.submit())
        ttk.Button(self, text="Log in", command=self.submit).grid(row=3, column=0, columnspan=2, pady=12)
        entry.focus()

    def submit(self):
        try:
            self.api.login(self.user.get(), self.pw.get())
        except ApiError as e:
            return messagebox.showerror("Login failed", str(e))
        self.on_success(self.user.get())


def main():
    root = tk.Tk()
    root.title("Library Admin Dashboard")
    root.geometry("900x560")
    api = ApiClient()

    def show_main(username):
        login.destroy()
        MainWindow(root, api, username)

    login = LoginWindow(root, api, show_main)
    root.mainloop()


if __name__ == "__main__":
    main()
