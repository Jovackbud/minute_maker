"""
AI Meeting Minutes Generator — GUI (Tkinter).
Fixes C6: All Tkinter calls (messagebox, set_status) routed through root.after() for thread safety.
Fixes C7: Uses timestamped output directory.
Fixes H1: Input validation.
Fixes M6: set_status uses root.after() instead of update_idletasks from worker thread.
Fixes M7: Assigned app variable used for reference.
"""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os
import sys
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.logger import get_logger

logger = get_logger("mmg.gui")


class MMGGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Meeting Minutes Generator")
        self.root.geometry("620x480")
        self.root.resizable(False, False)

        style = ttk.Style()
        style.theme_use('clam')

        self.audio_path = tk.StringVar()
        self.date_var = tk.StringVar(value=datetime.date.today().strftime('%Y-%m-%d'))
        self.start_var = tk.StringVar(value="10:00")
        self.attendees_var = tk.StringVar()

        self._create_widgets()

    def _create_widgets(self):
        frame = ttk.Frame(self.root, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)

        # Title
        ttk.Label(
            frame, text="Generate Meeting Minutes",
            font=("Segoe UI", 16, "bold")
        ).grid(row=0, column=0, columnspan=3, pady=(0, 20), sticky="w")

        # Audio File
        ttk.Label(frame, text="Audio File:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(frame, textvariable=self.audio_path, width=40, state='readonly').grid(
            row=1, column=1, sticky="w", padx=5, pady=5
        )
        ttk.Button(frame, text="Browse...", command=self._browse_file).grid(row=1, column=2, padx=5, pady=5)

        # Date
        ttk.Label(frame, text="Date (YYYY-MM-DD):").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(frame, textvariable=self.date_var, width=20).grid(row=2, column=1, sticky="w", padx=5, pady=5)

        # Start Time
        ttk.Label(frame, text="Start Time (HH:MM):").grid(row=3, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(frame, textvariable=self.start_var, width=20).grid(row=3, column=1, sticky="w", padx=5, pady=5)

        # Attendees
        ttk.Label(frame, text="Attendees (comma sep):").grid(row=4, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(frame, textvariable=self.attendees_var, width=40).grid(
            row=4, column=1, columnspan=2, sticky="w", padx=5, pady=5
        )

        # Generate Button
        self.generate_btn = ttk.Button(frame, text="Generate Minutes", command=self._start_generation)
        self.generate_btn.grid(row=5, column=0, columnspan=3, pady=20)

        # Progress Label
        self.status_var = tk.StringVar(value="Ready.")
        self.status_label = ttk.Label(frame, textvariable=self.status_var, font=("Segoe UI", 10, "italic"))
        self.status_label.grid(row=6, column=0, columnspan=3, pady=5)

    def _browse_file(self):
        filename = filedialog.askopenfilename(
            title="Select Audio File",
            filetypes=(("Audio Files", "*.wav *.mp3 *.m4a *.flac *.ogg"), ("All Files", "*.*"))
        )
        if filename:
            self.audio_path.set(filename)

    def _set_status(self, text: str):
        """Thread-safe status update — schedules on main thread via root.after()."""
        self.root.after(0, lambda: self.status_var.set(text))
        logger.info(f"GUI Status: {text}")

    def _show_info(self, title: str, message: str):
        """Thread-safe messagebox.showinfo — scheduled on main thread."""
        self.root.after(0, lambda: messagebox.showinfo(title, message))

    def _show_error(self, title: str, message: str):
        """Thread-safe messagebox.showerror — scheduled on main thread."""
        self.root.after(0, lambda: messagebox.showerror(title, message))

    def _enable_button(self):
        """Re-enable the generate button on the main thread."""
        self.root.after(0, lambda: self.generate_btn.config(state=tk.NORMAL))

    def _validate_inputs(self) -> tuple[str, str, list[str]] | None:
        """Validate all inputs. Returns (date, time, attendees) or None on failure."""
        if not self.audio_path.get():
            messagebox.showerror("Error", "Please select an audio file.")
            return None

        date_str = self.date_var.get().strip()
        time_str = self.start_var.get().strip()
        attendees_str = self.attendees_var.get().strip()

        if not date_str or not time_str or not attendees_str:
            messagebox.showerror("Error", "Please fill in all metadata fields.")
            return None

        # H1 fix: Validate formats
        try:
            datetime.datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error", f"Invalid date format: '{date_str}'. Use YYYY-MM-DD.")
            return None

        try:
            datetime.datetime.strptime(time_str, "%H:%M")
        except ValueError:
            messagebox.showerror("Error", f"Invalid time format: '{time_str}'. Use HH:MM (24-hour).")
            return None

        attendees = [a.strip() for a in attendees_str.split(",") if a.strip()]
        if not attendees:
            messagebox.showerror("Error", "At least one attendee is required.")
            return None

        return date_str, time_str, attendees

    def _start_generation(self):
        validated = self._validate_inputs()
        if validated is None:
            return

        date_str, time_str, attendees = validated
        self.generate_btn.config(state=tk.DISABLED)

        # Run in thread to keep GUI responsive
        thread = threading.Thread(target=self._run_pipeline, args=(date_str, time_str, attendees), daemon=True)
        thread.start()

    def _run_pipeline(self, date_str: str, time_str: str, attendees: list[str]):
        try:
            # Lazy import to avoid circular imports and module-level side effects
            from mmg import run_pipeline, _create_output_dir

            audio_file = self.audio_path.get()
            metadata = {
                "date": date_str,
                "start": time_str,
                "attendees": attendees
            }

            # C7 fix: timestamped output directory
            output_dir = _create_output_dir(date_str)

            # Pass _set_status as callback so GUI shows step-by-step progress
            docx_path = run_pipeline(
                audio_file, metadata, output_dir,
                progress_callback=self._set_status
            )

            self._set_status("Finished successfully!")
            self._show_info("Success", f"Minutes generated successfully!\nSaved at: {docx_path}")

        except Exception as e:
            self._set_status(f"Error: {str(e)}")
            logger.error(f"GUI Pipeline Error: {str(e)}", exc_info=True)
            self._show_error("Pipeline Error", f"An error occurred:\n{str(e)}")
        finally:
            self._enable_button()


def main():
    root = tk.Tk()
    _app = MMGGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
