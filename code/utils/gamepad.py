import errno
import select
import time
import traceback

from PyQt6.QtCore import QThread, Qt, QEvent, QCoreApplication
from PyQt6.QtGui import QKeyEvent

try:
    import evdev
    from evdev import ecodes, InputDevice, list_devices
    EVDEV_AVAILABLE = True
except Exception:
    EVDEV_AVAILABLE = False


class GamepadManager(QThread):
    """
    Lê controles via evdev em uma thread separada e converte os eventos
    em teclas virtuais (setas, Enter, Esc).

    Comportamento garantido:
    - Controle conectado antes de abrir o app: funciona.
    - Controle conectado com o app já aberto: funciona (re-scan periódico).
    - Controle desconectado: não crasha e a leitura continua viva.
    - Reconectar ou trocar de controle: volta a funcionar sozinho.

    A thread NUNCA morre por erro de I/O: cada ciclo é protegido e, se
    qualquer coisa escapar, o estado é descartado e o ciclo seguinte
    recomeça do zero.
    """

    SCAN_INTERVAL = 1.0
    FAILED_RETRY_INTERVAL = 5.0
    RECOVERY_DELAY = 0.25

    INITIAL_DELAY = 0.40
    REPEAT_INTERVAL = 0.12

    DEADZONE = 12000

    def __init__(self, app, parent=None):
        super().__init__(parent)

        self.app = app
        self._running = False

        self.devices_by_path = {}
        self.ignored_paths = set()
        self.failed_paths = set()

        self.last_scan = 0.0
        self.last_failed_retry = 0.0

        self.current_arrow = None
        self.next_repeat_time = 0.0

        self.hat_x = 0
        self.hat_y = 0
        self.stick_x = 0
        self.stick_y = 0

        # code -> {"dir": Qt.Key.Key_..., "count": int}
        self.active_buttons = {}

    # ------------------------------------------------------------------ #
    # Ciclo de vida                                                      #
    # ------------------------------------------------------------------ #

    def run(self):
        # Última linha de defesa: nada pode escapar de run().
        # Se escapar, o PyQt6 aborta o aplicativo inteiro.
        try:
            self._main_loop()
        except BaseException as e:
            print(f"[Gamepad] Erro inesperado (thread encerrada com segurança): {e}")
        finally:
            self._close_all()

    def stop(self):
        self._running = False

        if not self.isFinished():
            self.wait(1500)

    def _main_loop(self):
        if not EVDEV_AVAILABLE:
            print("evdev não está disponível. Suporte a controle desativado.")
            return

        self._running = True

        now = time.monotonic()
        self.last_scan = now
        self.last_failed_retry = now

        self._refresh_devices()

        while self._running:
            try:
                self._loop_iteration()
            except BaseException as e:
                # A thread nunca pode morrer: descarta tudo e recomeça.
                # É isso que permite desconectar / reconectar / trocar de
                # controle sem crashar e sem precisar reabrir o app.
                print(f"[Gamepad] Erro no ciclo de leitura (recuperado): {e}")
                traceback.print_exc()
                self._recover()

    def _loop_iteration(self):
        now = time.monotonic()

        if now - self.last_scan >= self.SCAN_INTERVAL:
            if now - self.last_failed_retry >= self.FAILED_RETRY_INTERVAL:
                self.failed_paths.clear()
                self.last_failed_retry = now

            self._refresh_devices()
            self.last_scan = now

        devs = list(self.devices_by_path.values())

        if devs:
            try:
                readable, _, _ = select.select(devs, [], [], 0.05)
            except (OSError, ValueError):
                # Descritor inválido (ex.: controle removido no meio do ciclo).
                self._refresh_devices()
                time.sleep(0.05)
                return

            for dev in readable:
                self._read_device(dev)
        else:
            time.sleep(0.05)

        self._maybe_repeat(time.monotonic())

    def _recover(self):
        self._close_all()
        self.failed_paths.clear()
        self.last_scan = 0.0  # força re-scan imediato no próximo ciclo
        time.sleep(self.RECOVERY_DELAY)

    def _close_all(self):
        for dev in list(self.devices_by_path.values()):
            self._safe_close(dev)

        self.devices_by_path.clear()
        self._reset_direction_state()

    @staticmethod
    def _safe_close(dev):
        try:
            dev.close()
        except Exception:
            pass

        # Impede que o objeto seja reutilizado mesmo se o close falhar.
        try:
            dev.fd = -1
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Detecção / hotplug                                                 #
    # ------------------------------------------------------------------ #

    def _refresh_devices(self):
        if not EVDEV_AVAILABLE:
            return

        try:
            current_paths = set(list_devices())
        except Exception as e:
            print(f"[Gamepad] Erro ao listar dispositivos: {e}")
            return

        # Remover dispositivos que não existem mais.
        for path in list(self.devices_by_path.keys()):
            if path not in current_paths:
                self._remove_device_by_path(path)

        self.ignored_paths &= current_paths
        self.failed_paths &= current_paths

        # Adicionar novos dispositivos (hotplug).
        for path in sorted(current_paths - set(self.devices_by_path.keys())):
            if path in self.ignored_paths or path in self.failed_paths:
                continue

            try:
                dev = InputDevice(path)
            except Exception:
                self.failed_paths.add(path)
                continue

            try:
                is_gamepad = self._is_gamepad(dev)
            except Exception:
                is_gamepad = False

            if is_gamepad:
                self.devices_by_path[path] = dev
            else:
                self._safe_close(dev)
                self.ignored_paths.add(path)

    def _is_gamepad(self, dev):
        caps = dev.capabilities(absinfo=False)

        keys = caps.get(ecodes.EV_KEY, [])
        abs_caps = caps.get(ecodes.EV_ABS, [])

        btn_gamepad = getattr(ecodes, "BTN_GAMEPAD", 0x130)
        btn_south = getattr(ecodes, "BTN_SOUTH", 0x130)
        btn_a = getattr(ecodes, "BTN_A", 0x130)

        btn_dpad_up = getattr(ecodes, "BTN_DPAD_UP", 0x220)
        btn_dpad_down = getattr(ecodes, "BTN_DPAD_DOWN", 0x221)
        btn_dpad_left = getattr(ecodes, "BTN_DPAD_LEFT", 0x222)
        btn_dpad_right = getattr(ecodes, "BTN_DPAD_RIGHT", 0x223)

        abs_hat_x = getattr(ecodes, "ABS_HAT0X", 0x10)
        abs_hat_y = getattr(ecodes, "ABS_HAT0Y", 0x11)
        abs_x = getattr(ecodes, "ABS_X", 0x00)

        dpad_codes = (btn_dpad_up, btn_dpad_down, btn_dpad_left, btn_dpad_right)

        gamepad_keys = (
            btn_gamepad in keys
            or btn_south in keys
            or btn_a in keys
            or any(code in keys for code in dpad_codes)
        )

        gamepad_axes = (
            abs_hat_x in abs_caps
            or abs_hat_y in abs_caps
            or abs_x in abs_caps
        )

        has_dpad_keys = any(code in keys for code in dpad_codes)

        return gamepad_keys and (gamepad_axes or has_dpad_keys)

    def _remove_device_by_path(self, path):
        dev = self.devices_by_path.pop(path, None)

        if dev is not None:
            self._safe_close(dev)
            self._reset_direction_state()

        # Re-scan imediato no próximo ciclo: se o controle for reconectado
        # (ou outro for conectado), ele é detectado o quanto antes.
        self.last_scan = 0.0

    def _remove_device(self, dev):
        path = getattr(dev, "path", None)

        if path is not None and path in self.devices_by_path:
            self._remove_device_by_path(path)
            return

        for p, d in list(self.devices_by_path.items()):
            if d is dev:
                self._remove_device_by_path(p)
                break

    def _reset_direction_state(self):
        self.current_arrow = None
        self.next_repeat_time = 0.0

        self.hat_x = 0
        self.hat_y = 0
        self.stick_x = 0
        self.stick_y = 0

        self.active_buttons.clear()

    # ------------------------------------------------------------------ #
    # Leitura de eventos                                                 #
    # ------------------------------------------------------------------ #

    def _read_device(self, dev):
        try:
            events = dev.read()
        except BlockingIOError:
            return
        except OSError as e:
            # Errno 19 (ENODEV): o controle foi desconectado.
            # Remoção silenciosa — é um evento normal.
            if e.errno != errno.ENODEV:
                print(f"[Gamepad] Erro de I/O ({e}); dispositivo removido.")
            self._remove_device(dev)
            return
        except Exception as e:
            print(f"[Gamepad] Erro ao ler controle: {e}")
            self._remove_device(dev)
            return

        for event in events:
            try:
                self._handle_event(event)
            except Exception as e:
                print(f"[Gamepad] Erro ao processar evento: {e}")

    def _handle_event(self, event):
        if event.type == ecodes.EV_KEY:
            # 1 = pressionou, 0 = soltou, 2 = repetição (ignoramos)
            if event.value not in (0, 1):
                return

            pressed = event.value == 1

            action_key = self._map_action_button(event.code)

            if action_key is not None:
                if pressed:
                    self._send_key(action_key, True)
                return

            direction_key = self._map_direction_button(event.code)

            if direction_key is not None:
                self._update_button_direction(event.code, direction_key, pressed)
                return

        elif event.type == ecodes.EV_ABS:
            if event.code == ecodes.ABS_HAT0X:
                self.hat_x = event.value
                self._update_direction()
            elif event.code == ecodes.ABS_HAT0Y:
                self.hat_y = event.value
                self._update_direction()
            elif event.code == ecodes.ABS_X:
                self.stick_x = event.value
                self._update_direction()
            elif event.code == ecodes.ABS_Y:
                self.stick_y = event.value
                self._update_direction()

    # ------------------------------------------------------------------ #
    # Mapeamento                                                         #
    # ------------------------------------------------------------------ #

    def _map_action_button(self, code):
        btn_south = getattr(ecodes, "BTN_SOUTH", 0x130)
        btn_a = getattr(ecodes, "BTN_A", 0x130)

        btn_east = getattr(ecodes, "BTN_EAST", 0x131)
        btn_b = getattr(ecodes, "BTN_B", 0x131)

        btn_start = getattr(ecodes, "BTN_START", 0x13B)
        btn_select = getattr(ecodes, "BTN_SELECT", 0x13A)

        if code in (btn_south, btn_a):
            return Qt.Key.Key_Return

        if code in (btn_east, btn_b, btn_start, btn_select):
            return Qt.Key.Key_Escape

        return None

    def _map_direction_button(self, code):
        btn_dpad_up = getattr(ecodes, "BTN_DPAD_UP", 0x220)
        btn_dpad_down = getattr(ecodes, "BTN_DPAD_DOWN", 0x221)
        btn_dpad_left = getattr(ecodes, "BTN_DPAD_LEFT", 0x222)
        btn_dpad_right = getattr(ecodes, "BTN_DPAD_RIGHT", 0x223)

        if code == btn_dpad_up:
            return Qt.Key.Key_Up
        if code == btn_dpad_down:
            return Qt.Key.Key_Down
        if code == btn_dpad_left:
            return Qt.Key.Key_Left
        if code == btn_dpad_right:
            return Qt.Key.Key_Right

        return None

    def _update_button_direction(self, code, direction, pressed):
        if pressed:
            if code in self.active_buttons:
                self.active_buttons[code]["count"] += 1
            else:
                self.active_buttons[code] = {
                    "dir": direction,
                    "count": 1,
                }
        else:
            if code in self.active_buttons:
                self.active_buttons[code]["count"] -= 1

                if self.active_buttons[code]["count"] <= 0:
                    del self.active_buttons[code]

        self._update_direction()

    def _direction_key(self):
        x = 0
        y = 0

        if self.hat_x != 0:
            x = self.hat_x
        elif abs(self.stick_x) > self.DEADZONE:
            x = 1 if self.stick_x > 0 else -1

        if self.hat_y != 0:
            y = self.hat_y
        elif abs(self.stick_y) > self.DEADZONE:
            y = 1 if self.stick_y > 0 else -1

        if y < 0:
            return Qt.Key.Key_Up
        if y > 0:
            return Qt.Key.Key_Down
        if x < 0:
            return Qt.Key.Key_Left
        if x > 0:
            return Qt.Key.Key_Right

        if self.active_buttons:
            return list(self.active_buttons.values())[-1]["dir"]

        return None

    def _update_direction(self):
        new_key = self._direction_key()
        now = time.monotonic()

        if new_key == self.current_arrow:
            return

        if new_key is not None:
            self._send_key(new_key, True)
            self.next_repeat_time = now + self.INITIAL_DELAY
        else:
            self.next_repeat_time = 0.0

        self.current_arrow = new_key

    def _maybe_repeat(self, now):
        if self.current_arrow is None:
            return

        if now >= self.next_repeat_time:
            self._send_key(self.current_arrow, True, autorepeat=True)
            self.next_repeat_time = now + self.REPEAT_INTERVAL

    def _send_key(self, key, pressed, autorepeat=False):
        # Envia apenas KeyPress (evita efeitos colaterais de "soltar" a
        # tecla depois que a tela já mudou).
        if not pressed:
            return

        try:
            widget = self.app.focusWidget()

            if widget is None:
                widget = self.app.activeWindow()

            if widget is None:
                return

            event = QKeyEvent(
                QEvent.Type.KeyPress,
                key,
                Qt.KeyboardModifier.NoModifier,
                "",
                autorepeat,
                1
            )

            QCoreApplication.postEvent(widget, event)
        except Exception as e:
            print(f"[Gamepad] Erro ao enviar tecla: {e}")