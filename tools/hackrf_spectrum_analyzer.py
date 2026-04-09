#!/usr/bin/env python3
"""Simple real-time spectrum analyzer for HackRF on macOS/Linux via SoapySDR.

Requirements (macOS example):
  brew install soapysdr soapyhackrf
  python3 -m pip install numpy matplotlib
"""

from __future__ import annotations

import argparse
import signal
import sys
from dataclasses import dataclass

APP_VERSION = "2.0"


@dataclass
class AnalyzerConfig:
    center_freq_hz: float
    sample_rate_hz: float
    bandwidth_hz: float
    lna_gain_db: float
    vga_gain_db: float
    fft_size: int
    fps: float
    demo_mode: bool
    save_preview: str | None


class HackRFSpectrumAnalyzer:
    def __init__(self, cfg: AnalyzerConfig) -> None:
        try:
            import SoapySDR  # type: ignore
            from SoapySDR import SOAPY_SDR_CF32, SOAPY_SDR_RX  # type: ignore
        except ImportError as exc:  # pragma: no cover - import guard for user UX
            raise SystemExit(
                "SoapySDR non trovato. Installa con `brew install soapysdr soapyhackrf` "
                "e verifica che Python possa importare SoapySDR."
            ) from exc

        try:
            import numpy as np
        except ImportError as exc:
            raise SystemExit(
                "NumPy non trovato. Installa con `python3 -m pip install numpy`."
            ) from exc

        self.cfg = cfg
        self._running = True
        self.np = np
        self.soapy_rx = SOAPY_SDR_RX

        self.device = SoapySDR.Device(dict(driver="hackrf"))
        self.device.setSampleRate(self.soapy_rx, 0, cfg.sample_rate_hz)
        self.device.setFrequency(self.soapy_rx, 0, cfg.center_freq_hz)
        self.device.setBandwidth(self.soapy_rx, 0, cfg.bandwidth_hz)
        self.device.setGain(self.soapy_rx, 0, "LNA", cfg.lna_gain_db)
        self.device.setGain(self.soapy_rx, 0, "VGA", cfg.vga_gain_db)

        self.stream = self.device.setupStream(self.soapy_rx, SOAPY_SDR_CF32)
        self.device.activateStream(self.stream)

        self.window = self.np.hanning(cfg.fft_size)
        self.iq_buffer = self.np.zeros(cfg.fft_size, dtype=self.np.complex64)
        self.max_hold = self.np.full(cfg.fft_size, -140.0, dtype=self.np.float32)
        self.max_hold_enabled = True

        self.freq_axis_hz = self.np.fft.fftshift(
            self.np.fft.fftfreq(cfg.fft_size, d=1.0 / cfg.sample_rate_hz)
        ) + cfg.center_freq_hz

    def stop(self) -> None:
        self._running = False

    def close(self) -> None:
        self.device.deactivateStream(self.stream)
        self.device.closeStream(self.stream)

    def read_block(self):
        sr = self.device.readStream(self.stream, [self.iq_buffer], self.cfg.fft_size)
        if sr.ret <= 0:
            return self.np.zeros(self.cfg.fft_size, dtype=self.np.complex64)
        if sr.ret < self.cfg.fft_size:
            padded = self.np.zeros(self.cfg.fft_size, dtype=self.np.complex64)
            padded[: sr.ret] = self.iq_buffer[: sr.ret]
            return padded
        return self.iq_buffer.copy()

    def compute_spectrum_db(self, iq):
        spectrum = self.np.fft.fftshift(self.np.fft.fft(iq * self.window, n=self.cfg.fft_size))
        power = self.np.abs(spectrum) ** 2
        power /= self.np.maximum(self.np.sum(self.window**2), 1e-12)
        return 10.0 * self.np.log10(power + 1e-12)

    def set_center_frequency(self, center_freq_hz: float) -> None:
        self.cfg.center_freq_hz = center_freq_hz
        self.device.setFrequency(self.soapy_rx, 0, center_freq_hz)
        self.freq_axis_hz = self.np.fft.fftshift(
            self.np.fft.fftfreq(self.cfg.fft_size, d=1.0 / self.cfg.sample_rate_hz)
        ) + center_freq_hz

    def reset_max_hold(self) -> None:
        self.max_hold = self.np.full(self.cfg.fft_size, -140.0, dtype=self.np.float32)

    def run(self) -> None:
        try:
            import matplotlib.pyplot as plt
            from matplotlib.animation import FuncAnimation
            from matplotlib.widgets import Button, CheckButtons, TextBox
        except ImportError as exc:
            raise SystemExit(
                "Matplotlib non trovato. Installa con `python3 -m pip install matplotlib`."
            ) from exc

        plt.style.use("dark_background")
        fig = plt.figure(figsize=(12, 8))
        gs = fig.add_gridspec(
            nrows=8,
            ncols=1,
            height_ratios=[4, 2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2],
            hspace=0.45,
        )
        ax = fig.add_subplot(gs[0, 0])
        ax_w = fig.add_subplot(gs[1, 0], sharex=ax)

        line, = ax.plot(
            self.freq_axis_hz / 1e6,
            self.np.full(self.cfg.fft_size, -120.0),
            label="Live",
            linewidth=1.1,
        )
        line_max, = ax.plot(
            self.freq_axis_hz / 1e6,
            self.max_hold,
            label="Max Hold",
            linewidth=1.0,
            alpha=0.7,
            color="#ff8c00",
        )

        ax.set_title("HackRF Spectrum Analyzer (real-time)")
        ax.set_ylabel("Power (dBFS)")
        ax.set_ylim(-140, 20)
        ax.grid(True, alpha=0.25)
        ax.legend(loc="upper right")

        waterfall_depth = 220
        waterfall = self.np.full((waterfall_depth, self.cfg.fft_size), -120.0, dtype=self.np.float32)
        wf_img = ax_w.imshow(
            waterfall,
            aspect="auto",
            cmap="turbo",
            vmin=-120,
            vmax=-20,
            extent=[
                (self.cfg.center_freq_hz - self.cfg.sample_rate_hz / 2) / 1e6,
                (self.cfg.center_freq_hz + self.cfg.sample_rate_hz / 2) / 1e6,
                0,
                waterfall_depth,
            ],
            origin="lower",
        )
        ax_w.set_xlabel("Frequency (MHz)")
        ax_w.set_ylabel("Waterfall")
        ax_w.grid(False)
        cbar = fig.colorbar(wf_img, ax=ax_w, pad=0.01)
        cbar.set_label("dBFS")

        def _set_x_limits() -> None:
            span_hz = self.cfg.sample_rate_hz
            x0 = (self.cfg.center_freq_hz - span_hz / 2) / 1e6
            x1 = (self.cfg.center_freq_hz + span_hz / 2) / 1e6
            ax.set_xlim(x0, x1)
            wf_img.set_extent([x0, x1, 0, waterfall_depth])

        _set_x_limits()

        state = {"paused": False}

        def _update(_frame: int):
            if not self._running or state["paused"]:
                return (line, line_max, wf_img)
            iq = self.read_block()
            db = self.compute_spectrum_db(iq)
            line.set_xdata(self.freq_axis_hz / 1e6)
            line.set_ydata(db)

            if self.max_hold_enabled:
                self.max_hold = self.np.maximum(self.max_hold, db)
            line_max.set_xdata(self.freq_axis_hz / 1e6)
            line_max.set_ydata(self.max_hold)

            waterfall[:-1, :] = waterfall[1:, :]
            waterfall[-1, :] = db
            wf_img.set_data(waterfall)
            return (line, line_max, wf_img)

        interval_ms = max(int(1000.0 / self.cfg.fps), 10)
        anim = FuncAnimation(fig, _update, interval=interval_ms, blit=True)
        fig._anim_ref = anim  # keep animation alive

        # Controls
        ax_freq = fig.add_axes([0.12, 0.01, 0.20, 0.045])
        text_freq = TextBox(ax_freq, "Freq (MHz)", initial=f"{self.cfg.center_freq_hz / 1e6:.6f}")

        ax_pause = fig.add_axes([0.35, 0.01, 0.10, 0.045])
        btn_pause = Button(ax_pause, "Pause")

        ax_reset = fig.add_axes([0.47, 0.01, 0.14, 0.045])
        btn_reset = Button(ax_reset, "Reset Max")

        ax_chk = fig.add_axes([0.64, 0.005, 0.20, 0.06])
        chk = CheckButtons(ax_chk, ["Max Hold"], [self.max_hold_enabled])

        ax_status = fig.add_axes([0.86, 0.01, 0.12, 0.045])
        ax_status.axis("off")
        status = ax_status.text(
            0.0,
            0.5,
            "RUN",
            va="center",
            ha="left",
            fontsize=10,
            color="#4cff4c",
        )

        def _on_freq_submit(value: str) -> None:
            try:
                mhz = float(value)
                if mhz <= 0:
                    raise ValueError
                self.set_center_frequency(mhz * 1e6)
                _set_x_limits()
                status.set_text(f"Tuned {mhz:.3f} MHz")
                status.set_color("#4cc9ff")
            except Exception:
                status.set_text("Freq err")
                status.set_color("#ff5050")

        def _on_pause(_event) -> None:
            state["paused"] = not state["paused"]
            btn_pause.label.set_text("Resume" if state["paused"] else "Pause")
            status.set_text("PAUSE" if state["paused"] else "RUN")
            status.set_color("#ffd24c" if state["paused"] else "#4cff4c")

        def _on_reset(_event) -> None:
            self.reset_max_hold()
            status.set_text("Max reset")
            status.set_color("#4cc9ff")

        def _on_check(_label: str) -> None:
            self.max_hold_enabled = not self.max_hold_enabled
            line_max.set_visible(self.max_hold_enabled)
            status.set_text("Max ON" if self.max_hold_enabled else "Max OFF")
            status.set_color("#4cc9ff")

        text_freq.on_submit(_on_freq_submit)
        btn_pause.on_clicked(_on_pause)
        btn_reset.on_clicked(_on_reset)
        chk.on_clicked(_on_check)

        def _on_close(_event) -> None:
            self.stop()

        fig.canvas.mpl_connect("close_event", _on_close)
        plt.tight_layout()
        plt.show()


def run_demo(cfg: AnalyzerConfig) -> int:
    """Run a fake spectrum preview without HackRF hardware."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit(
            "Matplotlib non trovato. Installa con `python3 -m pip install matplotlib`."
        ) from exc

    try:
        import numpy as np
    except ImportError as exc:
        raise SystemExit(
            "NumPy non trovato. Installa con `python3 -m pip install numpy`."
        ) from exc

    freq_axis_hz = np.fft.fftshift(np.fft.fftfreq(cfg.fft_size, d=1.0 / cfg.sample_rate_hz)) + cfg.center_freq_hz
    x_mhz = freq_axis_hz / 1e6

    rng = np.random.default_rng(42)
    noise = -95 + rng.normal(0, 1.2, cfg.fft_size)
    y = noise.copy()

    peaks = [
        (cfg.center_freq_hz - 0.20e6, -42, 0.015e6),
        (cfg.center_freq_hz + 0.05e6, -36, 0.010e6),
        (cfg.center_freq_hz + 0.23e6, -50, 0.020e6),
    ]
    for f0, level, width in peaks:
        g = np.exp(-((freq_axis_hz - f0) ** 2) / (2.0 * width**2))
        y = np.maximum(y, level * g + noise * (1.0 - g))

    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(x_mhz, y, color="#00d1ff", linewidth=1.2)
    ax.set_title("HackRF Spectrum Analyzer - DEMO Preview (no hardware)")
    ax.set_xlabel("Frequency (MHz)")
    ax.set_ylabel("Power (dBFS)")
    ax.set_ylim(-120, 10)
    ax.grid(True, alpha=0.25)
    ax.set_xlim(x_mhz.min(), x_mhz.max())
    plt.tight_layout()

    if cfg.save_preview:
        fig.savefig(cfg.save_preview, dpi=160)
        print(f"Anteprima salvata in: {cfg.save_preview}")
        plt.close(fig)
        return 0

    plt.show()
    return 0


def parse_args(argv: list[str]) -> AnalyzerConfig:
    parser = argparse.ArgumentParser(
        description="Real-time spectrum analyzer for HackRF via SoapySDR"
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {APP_VERSION}",
    )
    parser.add_argument("--freq", type=float, default=433.92e6, help="Center frequency (Hz)")
    parser.add_argument("--sample-rate", type=float, default=10e6, help="Sample rate (Hz)")
    parser.add_argument("--bandwidth", type=float, default=8e6, help="Analog filter BW (Hz)")
    parser.add_argument("--lna", type=float, default=24.0, help="LNA gain in dB")
    parser.add_argument("--vga", type=float, default=20.0, help="VGA gain in dB")
    parser.add_argument("--fft", type=int, default=4096, help="FFT size")
    parser.add_argument("--fps", type=float, default=20.0, help="Refresh rate")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Mostra un'anteprima simulata senza collegare HackRF",
    )
    parser.add_argument(
        "--save-preview",
        type=str,
        default=None,
        help="Salva l'anteprima demo su file PNG (es: preview.png)",
    )
    args = parser.parse_args(argv)

    if args.fft < 256 or (args.fft & (args.fft - 1)):
        raise SystemExit("FFT size must be a power of two and >= 256")

    return AnalyzerConfig(
        center_freq_hz=args.freq,
        sample_rate_hz=args.sample_rate,
        bandwidth_hz=args.bandwidth,
        lna_gain_db=args.lna,
        vga_gain_db=args.vga,
        fft_size=args.fft,
        fps=args.fps,
        demo_mode=args.demo,
        save_preview=args.save_preview,
    )


def main(argv: list[str]) -> int:
    cfg = parse_args(argv)
    print(f"[HackRF Analyzer {APP_VERSION}] Script in uso: {__file__}")

    if cfg.demo_mode:
        print("[HackRF Analyzer] Modalità DEMO attiva (nessun hardware)")
        return run_demo(cfg)

    print("[HackRF Analyzer] Modalità REALE attiva (lettura da HackRF)")
    analyzer = HackRFSpectrumAnalyzer(cfg)

    def _stop_handler(_signum, _frame) -> None:
        analyzer.stop()

    signal.signal(signal.SIGINT, _stop_handler)
    signal.signal(signal.SIGTERM, _stop_handler)

    try:
        analyzer.run()
    finally:
        analyzer.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
