"""Encoder sessions and the graphics card's load from the NVIDIA driver (NVML). Read-only."""

from contextlib import suppress

import pynvml as nvml  # installed by NVIDIA's nvidia-ml-py package

from stream_doctor.core.reading import Health, Reading, Session, is_discord

CODECS = {0: "H.264", 1: "HEVC", 2: "AV1"}
GB = 1024**3


class NvidiaReader:
    def __init__(self):
        self._gpus = None  # until the driver has answered

    def read(self, names):
        """`names` are the running programs, {pid: exe}. The health part only covers the graphics card."""
        try:
            return self._read(names)
        except nvml.NVMLError as error:
            self.close()  # connect again next time, for example after a driver update
            return Reading(error=f"The NVIDIA driver didn't answer: {error}")

    def close(self):
        self._gpus = None
        with suppress(nvml.NVMLError):
            nvml.nvmlShutdown()

    def _read(self, names):
        if self._gpus is None:
            nvml.nvmlInit()
            self._gpus = [nvml.nvmlDeviceGetHandleByIndex(i) for i in range(nvml.nvmlDeviceGetCount())]
        found = [(gpu, _session(row, names)) for gpu in self._gpus for row in _session_rows(gpu)]
        # With several cards, the load that matters is the one of the card that encodes for Discord.
        busy = next((gpu for gpu, session in found if is_discord(session.app)), None) or next(iter(self._gpus), None)
        return Reading(tuple(session for _gpu, session in found), _load(busy) if busy else Health())


def _session(row, names):
    return Session(
        app=names.get(row.pid, ""),
        codec=CODECS.get(row.codecType, "Unknown"),
        width=row.hResolution,
        height=row.vResolution,
        fps=row.averageFps,
        latency_ms=row.encodeLatency / 1000,  # NVML gives microseconds
    )


def _session_rows(gpu):
    """NVML asks for the count first and the list second. The list can grow in between, so retry."""
    for attempt in range(3):
        try:
            return nvml.nvmlDeviceGetEncoderSessions(gpu)
        except nvml.NVMLError as error:
            if error.value != nvml.NVML_ERROR_INSUFFICIENT_SIZE or attempt == 2:
                raise


def _load(gpu):
    load = _ask(nvml.nvmlDeviceGetUtilizationRates, gpu)
    encoder = _ask(nvml.nvmlDeviceGetEncoderUtilization, gpu)
    memory = _ask(nvml.nvmlDeviceGetMemoryInfo, gpu)
    return Health(
        gpu=load and load.gpu,
        encoder=encoder and encoder[0],  # the other one is the sampling period
        vram=memory and memory.used / GB,
        vram_total=memory and memory.total / GB,
    )


def _ask(question, gpu):
    """None if this card doesn't offer the number."""
    try:
        return question(gpu)
    except nvml.NVMLError as error:
        if error.value != nvml.NVML_ERROR_NOT_SUPPORTED:
            raise
