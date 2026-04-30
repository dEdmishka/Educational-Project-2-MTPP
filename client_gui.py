import socket
import threading
import tkinter as tk
from tkinter import simpledialog, scrolledtext, messagebox
import sys

HOST = "127.0.0.1"
PORT = 5555


class ChatClientGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Чат-клієнт")
        self.root.geometry("500x500")

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.username = simpledialog.askstring(
            "Авторизація", "Введіть ваше унікальне ім'я:", parent=self.root
        )
        if not self.username:
            sys.exit(0)

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.sock.connect((HOST, PORT))
            prompt = self.sock.recv(1024).decode("utf-8")
            self.sock.send(self.username.encode("utf-8"))
        except Exception as e:
            messagebox.showerror(
                "Помилка підключення", f"Не вдалося підключитися до сервера: {e}"
            )
            sys.exit(0)

        self.build_gui()

        self.receive_thread = threading.Thread(target=self.receive_messages)
        self.receive_thread.daemon = True
        self.receive_thread.start()

    def build_gui(self):
        """Побудова елементів інтерфейсу"""
        self.chat_area = scrolledtext.ScrolledText(
            self.root, wrap=tk.WORD, state="disabled", font=("Arial", 10)
        )
        self.chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        bottom_frame = tk.Frame(self.root)
        bottom_frame.pack(padx=10, pady=(0, 10), fill=tk.X)

        self.msg_entry = tk.Entry(bottom_frame, font=("Arial", 12))
        self.msg_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.msg_entry.bind("<Return>", self.send_message)

        self.send_btn = tk.Button(
            bottom_frame,
            text="Відправити",
            command=self.send_message,
            bg="#4CAF50",
            fg="white",
        )
        self.send_btn.pack(side=tk.RIGHT)

        self.msg_entry.focus()

    def display_message(self, msg):
        """Виведення тексту у текстове поле з прокруткою вниз"""
        self.chat_area.config(state="normal")
        self.chat_area.insert(tk.END, msg)
        self.chat_area.yview(tk.END)
        self.chat_area.config(state="disabled")

    def receive_messages(self):
        """Фоновий процес прослуховування сервера"""
        while True:
            try:
                data = self.sock.recv(1024).decode("utf-8")
                if not data:
                    self.display_message("\nЗ'єднання з сервером розірвано.\n")
                    self.sock.close()
                    break
                self.display_message(data)
            except Exception as e:
                print("Помилка отримання даних:", e)
                self.sock.close()
                break

    def send_message(self, event=None):
        """Відправка повідомлення на сервер"""
        msg = self.msg_entry.get().strip()
        if msg:
            try:
                if not msg.startswith("/"):
                    self.display_message(f"Ви: {msg}\n")

                self.sock.send(msg.encode("utf-8"))
                self.msg_entry.delete(0, tk.END)

                if msg == "/quit":
                    self.on_closing()
            except Exception as e:
                messagebox.showerror("Помилка", "З'єднання втрачено.")

    def on_closing(self):
        """Дії при закритті вікна"""
        try:
            self.sock.send("/quit".encode("utf-8"))
            self.sock.close()
        except:
            pass
        self.root.destroy()
        sys.exit(0)


if __name__ == "__main__":
    root = tk.Tk()
    app = ChatClientGUI(root)
    root.mainloop()
