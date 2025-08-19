import socket
import threading
import time
import vgamepad as vg
import struct
import queue

# --- Configurações ---
HOST_IP = '0.0.0.0'
PORTA_UDP = 8080

# Fila e sinal para comunicação entre threads
data_queue = queue.Queue(maxsize=5)
stop_thread = False

def udp_receiver_thread():
    """Thread dedicada a receber pacotes binários e decodificá-los com struct."""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_socket.bind((HOST_IP, PORTA_UDP))
    print("✅ Thread de Rede (modo binário) iniciada, escutando...")
    
    STRUCT_FORMAT = "<bbBBB" 
    STRUCT_SIZE = struct.calcsize(STRUCT_FORMAT)

    while not stop_thread:
        try:
            data, _ = server_socket.recvfrom(1024)
            
            if len(data) == STRUCT_SIZE:
                unpacked_data = struct.unpack(STRUCT_FORMAT, data)
                state = {
                    'x': unpacked_data[0],
                    'y': unpacked_data[1],
                    'a': unpacked_data[2],
                    'x_btn': unpacked_data[3],
                    'joy_btn': unpacked_data[4]
                }

                if data_queue.full():
                    data_queue.get_nowait()
                data_queue.put_nowait(state)
        except Exception:
            pass
    
    server_socket.close()
    print("🛑 Thread de Rede Encerrada.")

# --- Lógica Principal ---
if __name__ == "__main__":
    receiver = threading.Thread(target=udp_receiver_thread, daemon=True)
    receiver.start()

    gamepad = vg.VX360Gamepad()
    print("✅ Gamepad Virtual Criado")

    last_state = {}

    try:
        while True:
            newest_data = None
            try:
                while not data_queue.empty():
                    newest_data = data_queue.get_nowait()
            except queue.Empty:
                pass

            if newest_data:
                last_state = newest_data
            if not last_state:
                time.sleep(1/120)
                continue

            # --- ROTAÇÃO E MAPEAMENTO DOS INPUTS ---
            
            # Pega os valores originais e normaliza para -1.0 a 1.0
            original_x = float(last_state.get('x', 0)) / 127.0
            original_y = float(last_state.get('y', 0)) / 127.0
            
            # Aplica a rotação de 90 graus nos eixos:
            # - O Y original (cima/baixo) controla o eixo X virtual (direita/esquerda)
            # - O X original (esquerda/direita) controla o eixo Y virtual (cima/baixo), invertido.
            axis_x = original_y
            axis_y = -original_x
            
            # Lê o estado dos botões
            btn_a_on = last_state.get('a', 0) == 1
            btn_x_on = last_state.get('x_btn', 0) == 1
            btn_joy_on = last_state.get('joy_btn', 0) == 1
            
            # --- ATUALIZAÇÃO DO JOYSTICK VIRTUAL ---
            gamepad.left_joystick_float(x_value_float=axis_x, y_value_float=axis_y)
            
            # Botão A
            if btn_a_on: gamepad.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A)
            else: gamepad.release_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A)

            # Botão X
            if btn_x_on: gamepad.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_X)
            else: gamepad.release_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_X)

            # --- ALTERAÇÃO DO BOTÃO DO ANALÓGICO ---
            # O clique do analógico agora controla o RB (Right Bumper/Shoulder)
            if btn_joy_on:
                gamepad.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER)
            else:
                gamepad.release_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER)

            gamepad.update()
            
            print(f"X: {axis_x:+.2f} | Y: {axis_y:+.2f} | A: {btn_a_on} | X: {btn_x_on} | RB: {btn_joy_on}", end='\r')
            
            time.sleep(1/1000)

    except KeyboardInterrupt:
        print("\nEncerrando...")
        stop_thread = True
        receiver.join()
        gamepad.reset()
        gamepad.update()
        print("Aplicação finalizada.")
