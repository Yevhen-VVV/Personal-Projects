"""Encoder sessions from the NVIDIA driver (NVML). Read-only."""

from contextlib import suppress

import pynvml as nvml  # installed by NVIDIA's nvidia-ml-py package

from stream_doctor.core.encoder import Reading, Session
from stream_doctor.sources.processes import process_names

CODECS = {0: "H.264", 1: "HEVC", 2: "AV1"}


class NvidiaReader:
    def __init__(self):
        self._gpus = None  # until the driver has answered

    def read(self):
        try:
            rows = self._rows()
        except nvml.NVMLError as error:
            self.close()  # connect again next time, for example after a driver update
            return Reading(error=f"The NVIDIA driver didn't answer: {error}")
        names = process_names() if rows else {}
        return Reading(
            tuple(
                Session(
                    app=names.get(row.pid, ""),
                    codec=CODECS.get(row.codecType, "Unknown"),
                    width=row.hResolution,
                    height=row.vResolution,
                    fps=row.averageFps,
                    latency_ms=row.encodeLatency / 1000,  # NVML gives microseconds
                )
                for row in rows
            )
        )

    def close(self):
        self._gpus = None
        with suppress(nvml.NVMLError):
            nvml.nvmlShutdown()

    def _rows(self):
        if self._gpus is None:
            nvml.nvmlInit()
            self._gpus = [nvml.nvmlDeviceGetHandleByIndex(i) for i in range(nvml.nvmlDeviceGetCount())]
        return [row for gpu in self._gpus for row in self._sessions(gpu)]

    @staticmethod
    def _sessions(gpu):
        """NVML asks for the count first and the list second. The list can grow in between, so retry."""
        for attempt in range(3):
            try:
                return nvml.nvmlDeviceGetEncoderSessions(gpu)
            except nvml.NVMLError as error:
                if error.value != nvml.NVML_ERROR_INSUFFICIENT_SIZE or attempt == 2:
                    raise
