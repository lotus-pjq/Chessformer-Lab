import platform
import shutil
import sys
import threading
import time
import winreg
from collections import deque

import psutil
import pynvml as nv

from .common import ROOT

gpu = None


def identify():
    global gpu
    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    ) as key:
        name = winreg.QueryValueEx(key, "ProcessorNameString")[0]
    d = dict(
        os=platform.platform(),
        cpu=name.strip(),
        cores=psutil.cpu_count(False),
        threads=psutil.cpu_count(),
        memory_mib=round(psutil.virtual_memory().total / 2**20),
        python=sys.version.split()[0],
        arch=platform.machine(),
    )
    try:
        nv.nvmlInit()
        gpu = nv.nvmlDeviceGetHandleByIndex(0)
        cuda = nv.nvmlSystemGetCudaDriverVersion_v2()
        d.update(
            gpu=nv.nvmlDeviceGetName(gpu),
            driver=nv.nvmlSystemGetDriverVersion(),
            vram=round(nv.nvmlDeviceGetMemoryInfo(gpu).total / 2**20),
            cuda=f"{cuda // 1000}.{cuda % 1000 // 10}",
            compute=".".join(map(str, nv.nvmlDeviceGetCudaComputeCapability(gpu))),
        )
    except Exception as e:
        d["nvml_error"] = str(e)
    return d


HOST = identify()


def sample():
    d = dict(
        t=time.time(),
        cpu=psutil.cpu_percent(),
        memory=psutil.virtual_memory().percent,
        free=round(shutil.disk_usage(ROOT).free / 2**30, 1),
        gpu=None,
        vram=None,
    )
    if gpu is not None:
        try:
            d.update(
                vram=round(nv.nvmlDeviceGetMemoryInfo(gpu).used / 2**20),
                gpu=nv.nvmlDeviceGetUtilizationRates(gpu).gpu,
            )
        except nv.NVMLError:
            pass
    return d


class Monitor:
    def __init__(self):
        self.hist = deque(maxlen=600)
        self.stop = threading.Event()
        self.fast = False

    def start(self):
        self.stop.clear()

        def loop():
            while not self.stop.is_set():
                self.hist.append(sample())
                self.stop.wait(0.04 if self.fast else 1.0)

        threading.Thread(target=loop, daemon=True).start()

    def history(self):
        return list(self.hist)


monitor = Monitor()
