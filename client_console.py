import socket
import threading
import sys

HOST = "127.0.0.1"
PORT = 5555


def receive_messages(sock):
    """Потік для постійного прослуховування повідомлень від сервера"""
    while True:
        try:
            data = sock.recv(1024).decode("utf-8")
            if not data:
                print("\nЗ'єднання з сервером розірвано.")
                sock.close()
                sys.exit(0)
            print(data, end="")
        except Exception as e:
            print("\nПомилка отримання даних:", e)
            sock.close()
            sys.exit(0)


def start_client():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client.connect((HOST, PORT))
    except Exception as e:
        print("Не вдалося підключитися до сервера:", e)
        return

    prompt = client.recv(1024).decode("utf-8")
    print(prompt, end="")
    username = input()
    client.send(username.encode("utf-8"))

    recv_thread = threading.Thread(target=receive_messages, args=(client,))
    recv_thread.daemon = True
    recv_thread.start()

    while True:
        try:
            msg = input()
            client.send(msg.encode("utf-8"))
            if msg == "/quit":
                break
        except KeyboardInterrupt:
            client.send("/quit".encode("utf-8"))
            break

    client.close()


if __name__ == "__main__":
    start_client()
