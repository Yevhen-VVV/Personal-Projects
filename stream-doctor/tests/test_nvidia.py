import unittest
from types import SimpleNamespace
from unittest import mock

import pynvml as nvml

from stream_doctor.core.reading import Health, Session
from stream_doctor.sources import nvidia

GB = 1024**3
NAMES = {10: "Discord.exe", 20: "obs64.exe"}


def row(pid=10, codec=2, size=(2560, 1440), fps=60, microseconds=3200):
    return SimpleNamespace(
        pid=pid, codecType=codec, hResolution=size[0], vResolution=size[1], averageFps=fps, encodeLatency=microseconds
    )


class NvidiaReader(unittest.TestCase):
    """The reader against a made-up driver. `answers` is what each request for the session list returns."""

    def setUp(self):
        self.answers = []
        self.driver = {
            "nvmlInit": mock.Mock(),
            "nvmlShutdown": mock.Mock(),
            "nvmlDeviceGetCount": mock.Mock(return_value=1),
            "nvmlDeviceGetHandleByIndex": mock.Mock(side_effect=lambda index: f"gpu {index}"),
            "nvmlDeviceGetEncoderSessions": mock.Mock(side_effect=lambda gpu: self.next_answer()),
            "nvmlDeviceGetUtilizationRates": mock.Mock(return_value=SimpleNamespace(gpu=71, memory=30)),
            "nvmlDeviceGetEncoderUtilization": mock.Mock(return_value=[24, 167000]),
            "nvmlDeviceGetMemoryInfo": mock.Mock(return_value=SimpleNamespace(used=6 * GB, total=12 * GB)),
        }
        patch = mock.patch.multiple(nvidia.nvml, **self.driver)
        patch.start()
        self.addCleanup(patch.stop)
        self.reader = nvidia.NvidiaReader()

    def read(self):
        return self.reader.read(NAMES)

    def next_answer(self):
        answer = self.answers.pop(0)
        if isinstance(answer, int):
            raise nvml.NVMLError(answer)
        return answer

    def test_turns_driver_rows_into_sessions(self):
        self.answers = [[row(), row(pid=20, codec=0, size=(1920, 1080), fps=30, microseconds=950)]]
        got = self.read()
        self.assertEqual(
            got.sessions,
            (Session("Discord.exe", "AV1", 2560, 1440, 60, 3.2), Session("obs64.exe", "H.264", 1920, 1080, 30, 0.95)),
        )
        self.assertEqual((got.error, got.fake), ("", False))

    def test_every_codec_number(self):
        for number, name in ((0, "H.264"), (1, "HEVC"), (2, "AV1"), (255, "Unknown"), (7, "Unknown")):
            self.answers = [[row(codec=number)]]
            self.assertEqual(self.read().sessions[0].codec, name)

    def test_process_that_just_ended_has_no_name(self):
        self.answers = [[row(pid=99)]]
        self.assertEqual(self.read().sessions[0].app, "")

    def test_list_that_grows_between_the_drivers_two_calls_is_read_again(self):
        too_small = nvml.NVML_ERROR_INSUFFICIENT_SIZE
        self.answers = [too_small, too_small, [row()]]
        self.assertEqual(len(self.read().sessions), 1)
        self.answers = [too_small] * 3
        self.assertIn("The NVIDIA driver didn't answer", self.read().error)

    def test_connects_once_and_again_after_an_error(self):
        self.answers = [[row()], [row()], nvml.NVML_ERROR_GPU_IS_LOST, [row()]]
        errors = [self.read().error for _ in range(4)]
        self.assertEqual([bool(e) for e in errors], [False, False, True, False])
        self.assertEqual(self.driver["nvmlInit"].call_count, 2)
        self.assertEqual(self.driver["nvmlShutdown"].call_count, 1)

    def test_no_driver_at_all(self):
        self.driver["nvmlInit"].side_effect = nvml.NVMLError(nvml.NVML_ERROR_LIBRARY_NOT_FOUND)
        self.driver["nvmlShutdown"].side_effect = nvml.NVMLError(nvml.NVML_ERROR_UNINITIALIZED)
        self.assertIn("NVML Shared Library Not Found", self.read().error)

    def test_all_graphics_cards_are_asked(self):
        self.driver["nvmlDeviceGetCount"].return_value = 2
        self.answers = [[row()], [row(pid=20)]]
        self.assertEqual([s.app for s in self.read().sessions], ["Discord.exe", "obs64.exe"])

    def test_load_of_the_graphics_card(self):
        self.answers = [[]]
        self.assertEqual(self.read().health, Health(gpu=71, encoder=24, vram=6, vram_total=12))

    def test_with_several_cards_the_load_is_from_the_one_that_encodes_for_discord(self):
        self.driver["nvmlDeviceGetCount"].return_value = 2
        self.driver["nvmlDeviceGetUtilizationRates"].side_effect = {
            "gpu 0": SimpleNamespace(gpu=5, memory=0),
            "gpu 1": SimpleNamespace(gpu=95, memory=0),
        }.get
        self.answers = [[row(pid=20)], [row(pid=10)]]
        self.assertEqual(self.read().health.gpu, 95)
        self.answers = [[row(pid=20)], []]
        self.assertEqual(self.read().health.gpu, 5)

    def test_a_number_the_card_does_not_offer_is_left_out(self):
        for name in ("nvmlDeviceGetUtilizationRates", "nvmlDeviceGetEncoderUtilization", "nvmlDeviceGetMemoryInfo"):
            self.driver[name].side_effect = nvml.NVMLError(nvml.NVML_ERROR_NOT_SUPPORTED)
        self.answers = [[row()]]
        got = self.read()
        self.assertEqual((got.health, got.error, len(got.sessions)), (Health(), "", 1))

    def test_any_other_error_means_connecting_again(self):
        self.driver["nvmlDeviceGetMemoryInfo"].side_effect = nvml.NVMLError(nvml.NVML_ERROR_GPU_IS_LOST)
        self.answers = [[row()]]
        self.assertIn("The NVIDIA driver didn't answer", self.read().error)
        self.assertEqual(self.driver["nvmlShutdown"].call_count, 1)

    def test_a_pc_without_an_nvidia_card(self):
        self.driver["nvmlDeviceGetCount"].return_value = 0
        self.assertEqual((self.read().sessions, self.read().health), ((), Health()))


if __name__ == "__main__":
    unittest.main()
