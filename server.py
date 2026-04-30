import socket
import threading
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

HOST = "127.0.0.1"
PORT = 5555

welcome_msg = """
=== Доступні команди ===
/users - Список активних учасників
/groups - Список активних груп
/mygroups - Список груп, в яких ви знаходитесь
/broadcast <текст> - Повідомлення всім
/msg <користувач> <текст> - Приватне повідомлення
/join <група> - Приєднатися до групи
/leave <група> - Покинути групу
/groupmsg <група> <текст> - Надіслати повідомлення в групу
/quit - Вийти з чату
========================
"""

clients = {}  # username -> об'єкт socket
groups = {}  # group_name -> set(usernames)
offline_messages = {}  # username -> list(messages)

lock = threading.Lock()


def handle_client(conn, addr):
    """Обробник окремого клієнтського підключення"""
    try:
        conn.send("Введіть ваше унікальне ім'я: ".encode("utf-8"))
        username = conn.recv(1024).decode("utf-8").strip()

        with lock:
            if not username or username in clients:
                conn.send(
                    "Ім'я недійсне або вже зайняте. Відключення.\n".encode("utf-8")
                )
                conn.close()
                return

            clients[username] = conn
            if username not in offline_messages:
                offline_messages[username] = []

        logging.info(f"Користувач {username} підключився з {addr}")

        conn.send(welcome_msg.encode("utf-8"))

        with lock:
            if offline_messages[username]:
                conn.send(
                    "\n--- Ваші офлайн-повідомлення ---\n".format(username).encode(
                        "utf-8"
                    )
                )
                for msg in offline_messages[username]:
                    conn.send((msg + "\n").encode("utf-8"))
                offline_messages[username] = []
                conn.send("--------------------------------\n".encode("utf-8"))

        broadcast(f"[Система] {username} приєднався до чату!", exclude=username)

        while True:
            data = conn.recv(1024).decode("utf-8").strip()
            if not data:
                break

            if data.startswith("/"):
                parts = data.split(" ", 2)
                cmd = parts[0].lower()

                if cmd == "/users":
                    with lock:
                        active_users = ", ".join(clients.keys())
                    conn.send(f"Активні користувачі: {active_users}\n".encode("utf-8"))

                elif cmd == "/groups":
                    with lock:
                        if not groups:
                            conn.send("Наразі немає жодної групи.\n".encode("utf-8"))
                        else:
                            result = []
                            for group_name, members in groups.items():
                                if username in members:
                                    result.append(f"[*] {group_name}")
                                else:
                                    result.append(f"[ ] {group_name}")
                    if groups:
                        response = "Доступні групи:\n" + "\n".join(result) + "\n"
                        conn.send(response.encode("utf-8"))

                elif cmd == "/mygroups":
                    with lock:
                        user_groups = [
                            g for g, members in groups.items() if username in members
                        ]

                    if user_groups:
                        groups_list = ", ".join(user_groups)
                        conn.send(
                            f"Ви перебуваєте в групах: {groups_list}\n".encode("utf-8")
                        )
                    else:
                        conn.send("Ви не перебуваєте в жодній групі.\n".encode("utf-8"))

                elif cmd == "/broadcast":
                    if len(parts) > 1:
                        msg = data.split(" ", 1)[1]
                        broadcast(f"[Broadcast від {username}]: {msg}")

                elif cmd == "/msg":
                    if len(parts) == 3:
                        target = parts[1]
                        msg = parts[2]
                        send_private(username, target, msg)
                    else:
                        conn.send(
                            "Використання: /msg <користувач> <текст>\n".encode("utf-8")
                        )

                elif cmd == "/join":
                    if len(parts) >= 2:
                        group_name = parts[1]
                        with lock:
                            if group_name not in groups:
                                groups[group_name] = set()
                            groups[group_name].add(username)
                        conn.send(
                            f"Ви приєдналися до групи '{group_name}'.\n".encode("utf-8")
                        )

                elif cmd == "/leave":
                    if len(parts) >= 2:
                        group_name = parts[1]
                        with lock:
                            if group_name in groups and username in groups[group_name]:
                                groups[group_name].remove(username)

                                if not groups[group_name]:
                                    del groups[group_name]

                                conn.send(
                                    f"Ви вийшли з групи '{group_name}'.\n".encode(
                                        "utf-8"
                                    )
                                )
                            else:
                                conn.send(
                                    f"Ви не є учасником групи '{group_name}'.\n".encode(
                                        "utf-8"
                                    )
                                )
                    else:
                        conn.send("Використання: /leave <group_name>\n".encode("utf-8"))

                elif cmd == "/groupmsg":
                    if len(parts) == 3:
                        group_name = parts[1]
                        msg = parts[2]
                        send_group(username, group_name, msg)
                elif cmd == "/quit":
                    break
                else:
                    conn.send("Невідома команда.\n".encode("utf-8"))
            else:
                conn.send(
                    "Будь ласка, використовуйте команди (наприклад, /broadcast <текст>).\n".encode(
                        "utf-8"
                    )
                )

    except Exception as e:
        logging.error(f"Помилка з клієнтом {addr}: {e}")
    finally:
        disconnect_user(username, conn)


def broadcast(message, exclude=None):
    """Розсилка всім підключеним клієнтам"""
    with lock:
        for user, conn in list(clients.items()):
            if user != exclude:
                try:
                    conn.send((message + "\n").encode("utf-8"))
                except:
                    pass


def send_private(sender, target, message):
    """Відправка приватного повідомлення з офлайн-доставкою"""
    formatted_msg = f"[Приватне від {sender}]: {message}"
    with lock:
        if target in clients:
            try:
                clients[target].send((formatted_msg + "\n").encode("utf-8"))
                clients[sender].send(
                    f"Повідомлення надіслано користувачу {target}.\n".encode("utf-8")
                )
            except:
                pass
        else:
            if target not in offline_messages:
                offline_messages[target] = []
            offline_messages[target].append(formatted_msg)
            clients[sender].send(
                f"Користувач {target} офлайн. Повідомлення збережено та буде доставлено пізніше.\n".encode(
                    "utf-8"
                )
            )


def send_group(sender, group_name, message):
    """Відправка повідомлення учасникам групи"""
    with lock:
        if group_name in groups and sender in groups[group_name]:
            formatted_msg = f"[Група {group_name}] {sender}: {message}\n"
            for user in groups[group_name]:
                if user in clients:
                    try:
                        clients[user].send(formatted_msg.encode("utf-8"))
                    except:
                        pass
        else:
            clients[sender].send(
                "Група не існує або ви не є її учасником.\n".encode("utf-8")
            )


def disconnect_user(username, conn):
    """Коректне відключення користувача"""
    with lock:
        if username in clients:
            del clients[username]
    try:
        conn.close()
    except:
        pass
    logging.info(f"Користувач {username} відключився.")
    broadcast(f"[Система] {username} покинув чат.")


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen(5)
    logging.info(f"Сервер запущено на {HOST}:{PORT}. Очікування підключень...")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.daemon = True
        thread.start()


if __name__ == "__main__":
    start_server()
