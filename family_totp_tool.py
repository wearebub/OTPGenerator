#!/usr/bin/env python3
"""
Family TOTP QR Generator (GUI)

Creates a shared TOTP secret (Google Authenticator compatible) and saves a QR PNG.
Uses a simple Windows-friendly GUI (tkinter).

Requires:
  pip install pyotp qrcode[pil] pillow
"""

import re
from pathlib import Path

import pyotp
import qrcode

# GUI
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# Image preview
from PIL import Image, ImageTk


DEFAULT_ISSUER = "Family"
DEFAULT_LABEL = "Family Code"
DEFAULT_FILENAME = "family_qr.png"


def sanitize_filename(name: str) -> str:
    name = (name or "").strip().strip('"').strip("'")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "_", name)
    name = name.rstrip(". ").strip()
    if not name:
        name = DEFAULT_FILENAME
    if not name.lower().endswith(".png"):
        name += ".png"
    return name


def chunk_string(s: str, n: int = 4) -> str:
    return " ".join(s[i : i + n] for i in range(0, len(s), n))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Family Authenticator QR Generator")
        self.geometry("920x560")
        self.minsize(920, 560)

        self.secret = None
        self.qr_img_pil = None
        self.qr_img_tk = None

        self.issuer_var = tk.StringVar(value=DEFAULT_ISSUER)
        self.label_var = tk.StringVar(value=DEFAULT_LABEL)
        self.filename_var = tk.StringVar(value=DEFAULT_FILENAME)
        self.folder_var = tk.StringVar(value=str(Path.cwd()))

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 12, "pady": 8}

        # Top instructions
        header = ttk.Label(
            self,
            text="Generate a shared Google Authenticator style code (TOTP) for a family group.\n"
                 "This creates a new secret and a QR code you scan into an authenticator app.",
            justify="left"
        )
        header.pack(anchor="w", **pad)

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, **pad)

        left = ttk.Frame(main)
        right = ttk.Frame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right.pack(side="right", fill="both", expand=True)

        # Left inputs
        ttk.Label(left, text="Issuer (group name shown in the authenticator):").pack(anchor="w")
        ttk.Entry(left, textvariable=self.issuer_var).pack(fill="x")

        ttk.Label(left, text="Code name (label shown in the authenticator):").pack(anchor="w", pady=(10, 0))
        ttk.Entry(left, textvariable=self.label_var).pack(fill="x")

        ttk.Label(left, text="QR filename to save (PNG):").pack(anchor="w", pady=(10, 0))
        ttk.Entry(left, textvariable=self.filename_var).pack(fill="x")

        ttk.Label(left, text="Folder to save into:").pack(anchor="w", pady=(10, 0))
        folder_row = ttk.Frame(left)
        folder_row.pack(fill="x")
        ttk.Entry(folder_row, textvariable=self.folder_var).pack(side="left", fill="x", expand=True)
        ttk.Button(folder_row, text="Choose…", command=self.choose_folder).pack(side="left", padx=(8, 0))

        btn_row = ttk.Frame(left)
        btn_row.pack(fill="x", pady=(14, 0))

        ttk.Button(btn_row, text="Generate QR", command=self.generate_qr).pack(side="left")
        ttk.Button(btn_row, text="Save QR As…", command=self.save_qr_as, state="disabled").pack(side="left", padx=(8, 0))
        self.save_as_btn = btn_row.winfo_children()[-1]

        # Secret output
        ttk.Label(left, text="Base32 secret (treat like a password):").pack(anchor="w", pady=(18, 0))
        self.secret_box = tk.Text(left, height=4, wrap="word")
        self.secret_box.pack(fill="x")
        self.secret_box.insert("1.0", "Generate a QR to see the secret here.")
        self.secret_box.configure(state="disabled")

        secret_btn_row = ttk.Frame(left)
        secret_btn_row.pack(fill="x", pady=(8, 0))
        ttk.Button(secret_btn_row, text="Copy Secret", command=self.copy_secret, state="disabled").pack(side="left")
        self.copy_btn = secret_btn_row.winfo_children()[-1]

        # Safety note
        note = ttk.Label(
            left,
            text="Safety: Anyone with the QR or secret can generate valid codes.\n"
                 "After everyone scans, delete the QR file and empty Recycle Bin.",
            justify="left",
            foreground="#b08900"
        )
        note.pack(anchor="w", pady=(18, 0))

        # Right preview
        ttk.Label(right, text="QR Preview:").pack(anchor="w")
        self.preview_label = ttk.Label(right, text="(QR will appear here after you generate it)")
        self.preview_label.pack(fill="both", expand=True)

        # Style
        try:
            ttk.Style().theme_use("vista")
        except Exception:
            pass

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.folder_var.get() or str(Path.cwd()))
        if folder:
            self.folder_var.set(folder)

    def generate_qr(self):
        issuer = (self.issuer_var.get() or "").strip()
        label = (self.label_var.get() or "").strip()
        filename = sanitize_filename(self.filename_var.get())
        folder = (self.folder_var.get() or "").strip()

        if not issuer:
            messagebox.showerror("Missing issuer", "Please enter an issuer (example: Santa).")
            return
        if not label:
            messagebox.showerror("Missing code name", "Please enter a code name (example: Secret North Pole).")
            return
        if not folder:
            messagebox.showerror("Missing folder", "Please choose a folder to save into.")
            return

        out_path = Path(folder) / filename

        # Create secret and URI
        secret = pyotp.random_base32()
        uri = pyotp.totp.TOTP(secret).provisioning_uri(name=label, issuer_name=issuer)

        # Build QR
        img = qrcode.make(uri)  # returns PIL Image
        img.save(out_path)

        # Update state
        self.secret = secret
        self.qr_img_pil = img

        # Update preview
        self._set_preview_image(img)

        # Update secret box
        self._set_secret_text(secret)

        # Enable buttons
        self.copy_btn.configure(state="normal")
        self.save_as_btn.configure(state="normal")

        messagebox.showinfo("Saved", f"QR saved to:\n{out_path}")

    def _set_preview_image(self, pil_img):
        # Fit preview to a reasonable size
        max_w, max_h = 360, 360
        img = pil_img.copy()
        img.thumbnail((max_w, max_h))
        self.qr_img_tk = ImageTk.PhotoImage(img)
        self.preview_label.configure(image=self.qr_img_tk, text="")

    def _set_secret_text(self, secret: str):
        pretty = chunk_string(secret, 4)
        text = (
            f"{secret}\n\n"
            f"Spaced for manual entry:\n{pretty}\n"
        )
        self.secret_box.configure(state="normal")
        self.secret_box.delete("1.0", "end")
        self.secret_box.insert("1.0", text)
        self.secret_box.configure(state="disabled")

    def copy_secret(self):
        if not self.secret:
            return
        self.clipboard_clear()
        self.clipboard_append(self.secret)
        self.update()
        messagebox.showinfo("Copied", "Base32 secret copied to clipboard.")

    def save_qr_as(self):
        if self.qr_img_pil is None:
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG image", "*.png")],
            initialfile=sanitize_filename(self.filename_var.get()),
            initialdir=self.folder_var.get() or str(Path.cwd()),
        )
        if file_path:
            out = Path(file_path)
            self.qr_img_pil.save(out)
            messagebox.showinfo("Saved", f"QR saved to:\n{out}")


if __name__ == "__main__":
    App().mainloop()