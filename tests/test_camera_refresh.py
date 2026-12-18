"""Camera-equipped feeders still refresh without the media dependencies."""

import subprocess
import sys
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock

from custom_components.petkit_feeder.pypetkitapi.client import PetKitClient
from custom_components.petkit_feeder.pypetkitapi.const import D4H, D4SH
from custom_components.petkit_feeder.pypetkitapi.feeder_container import Feeder, FeederRecord


class CameraRefreshTests(IsolatedAsyncioTestCase):
    def test_import_without_media_dependencies(self):
        script = """
import sys
from importlib.abc import MetaPathFinder

class BlockMediaDependencies(MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname.split(".")[0] in {"aiofiles", "Crypto", "m3u8"}:
            raise ModuleNotFoundError(fullname)

sys.meta_path.insert(0, BlockMediaDependencies())
from custom_components.petkit_feeder import async_setup_entry
"""
        subprocess.run([sys.executable, "-B", "-c", script], check=True)

    async def test_camera_feeders_refresh_records(self):
        client = PetKitClient("test", "test", "CN", "UTC", session=MagicMock())
        devices = [
            SimpleNamespace(device_type=device_type, device_id=index)
            for index, device_type in enumerate((D4H, D4SH), start=1)
        ]
        client.account_data = [SimpleNamespace(device_list=devices)]
        client.petkit_entities = {
            device.device_id: Feeder.model_construct(id=device.device_id)
            for device in devices
        }
        client._fetch_device_data = AsyncMock()
        client._fetch_weekly_feeding_records = AsyncMock()
        client._execute_stats_tasks = AsyncMock()
        await client.get_devices_data()
        self.assertEqual(client._fetch_device_data.await_count, 2)
        for call in client._fetch_weekly_feeding_records.await_args_list:
            self.assertIn(call.args[0], devices)
        self.assertEqual(client._fetch_weekly_feeding_records.await_count, 2)
