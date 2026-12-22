"""Live point cloud viewer."""

import sys
import time

import numpy as np
import pyqtgraph as pg
import serial
from PyQt6 import QtCore, QtWidgets
from serial.tools import list_ports

from .device import SIMULATOR, Device
from .protocol import MAX_RPM

POINT_LIFETIME = 12.0  # s
REFRESH_MS = 33

BACKGROUND = "#111315"
FOREGROUND = "#9aa0a6"
POINT_RGB = (90, 170, 230)

STYLE = """
QWidget { background: #17191c; color: #d5d8db; font-size: 13px; }
QPushButton, QComboBox { background: #22262a; border: 1px solid #353a40; padding: 6px; }
QPushButton:hover { background: #2c3136; }
QPushButton:disabled { color: #5c6268; }
"""


class Viewer(QtWidgets.QMainWindow):
    samples_received = QtCore.pyqtSignal(float, list)

    def __init__(self, port: str | None = None, rpm: float = 60.0) -> None:
        super().__init__()
        self.setWindowTitle("Lidar360")
        self.resize(1200, 800)
        self.setStyleSheet(STYLE)
        self.device: Device | None = None
        self.points = np.empty((0, 3))  # t, x, y
        self._build(rpm)
        self.refresh_ports()
        if port:
            if self.ports.findText(port) < 0:
                self.ports.addItem(port)
            self.ports.setCurrentText(port)

        self.samples_received.connect(self.add_samples)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.update_plot)
        self.timer.start(REFRESH_MS)
        self.update_state()

    def _build(self, rpm: float) -> None:
        self.ports = QtWidgets.QComboBox()
        self.refresh = QtWidgets.QPushButton("Refresh ports")
        self.refresh.clicked.connect(self.refresh_ports)
        self.connect_button = QtWidgets.QPushButton()
        self.connect_button.clicked.connect(self.toggle_connection)

        self.speed_label = QtWidgets.QLabel()
        self.speed = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.speed.setRange(0, int(MAX_RPM))
        self.speed.valueChanged.connect(self.change_speed)
        self.speed.setValue(round(rpm))
        self.start_button = QtWidgets.QPushButton("Start")
        self.start_button.clicked.connect(self.start)
        self.stop_button = QtWidgets.QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop)
        clear = QtWidgets.QPushButton("Clear")
        clear.clicked.connect(self.clear)
        self.status = QtWidgets.QLabel()
        self.status.setWordWrap(True)

        panel = QtWidgets.QWidget()
        panel.setFixedWidth(220)
        column = QtWidgets.QVBoxLayout(panel)
        for widget in (self.ports, self.refresh, self.connect_button):
            column.addWidget(widget)
        column.addSpacing(16)
        for widget in (self.speed_label, self.speed, self.start_button, self.stop_button, clear):
            column.addWidget(widget)
        column.addStretch()
        column.addWidget(self.status)

        self.plot = pg.PlotWidget(background=BACKGROUND)
        self.plot.setAspectLocked(True)
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        for side, name in (("bottom", "x"), ("left", "y")):
            axis = self.plot.getAxis(side)
            axis.setPen(FOREGROUND)
            axis.setTextPen(FOREGROUND)
            axis.enableAutoSIPrefix(False)
            axis.setLabel(name, units="cm")
        self.plot.addItem(pg.ScatterPlotItem(x=[0], y=[0], symbol="+", size=12, pen=FOREGROUND))
        self.scatter = pg.ScatterPlotItem(size=3, pen=None)
        self.plot.addItem(self.scatter)

        central = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(central)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(panel)
        row.addWidget(self.plot)
        self.setCentralWidget(central)

    def refresh_ports(self) -> None:
        self.ports.clear()
        self.ports.addItems([p.device for p in list_ports.comports()] + [SIMULATOR])

    def update_state(self, message: str | None = None) -> None:
        connected = self.device is not None
        self.connect_button.setText("Disconnect" if connected else "Connect")
        self.ports.setEnabled(not connected)
        self.refresh.setEnabled(not connected)
        self.start_button.setEnabled(connected)
        self.stop_button.setEnabled(connected)
        self.state = message or ("Connected" if connected else "Disconnected")

    def toggle_connection(self) -> None:
        if self.device:
            self.disconnect_device()
            return
        try:
            self.device = Device(self.ports.currentText(), self.samples_received.emit)
        except (OSError, serial.SerialException) as exc:
            self.update_state(f"Error: {exc}")
        else:
            self.update_state()

    def disconnect_device(self) -> None:
        if self.device:
            self.device.close()
            error, self.device = self.device.error, None
            self.update_state(f"Error: {error}" if error else None)

    def start(self) -> None:
        if self.device:
            self.device.start(self.speed.value())
            self.update_state("Scanning")

    def stop(self) -> None:
        if self.device:
            self.device.stop()
            self.update_state("Stopped")

    def change_speed(self, rpm: int) -> None:
        self.speed_label.setText(f"Speed: {rpm} rpm")
        if self.device:
            self.device.set_speed(rpm)

    def clear(self) -> None:
        self.points = np.empty((0, 3))

    def add_samples(self, t: float, samples: list) -> None:
        polar = np.array([(s.angle, s.distance) for s in samples if s.valid]).reshape(-1, 2)
        angle, distance = np.radians(polar[:, 0]), polar[:, 1]
        new = np.column_stack(
            (np.full(len(polar), t), distance * np.cos(angle), distance * np.sin(angle))
        )
        self.points = np.vstack((self.points, new))

    def update_plot(self) -> None:
        if self.device and self.device.error:
            self.disconnect_device()
        now = time.monotonic()
        self.points = self.points[self.points[:, 0] > now - POINT_LIFETIME]
        age = np.clip((now - self.points[:, 0]) / POINT_LIFETIME, 0, 1)
        colors = np.empty((len(age), 4), dtype=np.ubyte)
        colors[:, :3] = POINT_RGB
        colors[:, 3] = 255 * (1 - age)
        if len(age):
            self.scatter.setData(x=self.points[:, 1], y=self.points[:, 2], brush=colors)
        else:
            self.scatter.clear()
        self.status.setText(f"{self.state}\n{len(age)} points")

    def closeEvent(self, event) -> None:
        self.disconnect_device()
        super().closeEvent(event)


def run(port: str | None = None, rpm: float = 60.0) -> int:
    app = QtWidgets.QApplication(sys.argv[:1])
    viewer = Viewer(port, rpm)
    if port:
        viewer.toggle_connection()
    viewer.show()
    return app.exec()
