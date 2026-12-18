"""Verify sensitive PetKit values stay available to callers and out of logs."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock

from custom_components.petkit_feeder.pypetkitapi.client import PetKitClient, PrepReq
from custom_components.petkit_feeder.pypetkitapi.feeder_container import Feeder, FeederRecord


class LogPrivacyTests(IsolatedAsyncioTestCase):
    async def test_request_logs_only_method_and_endpoint(self):
        session = MagicMock()
        response = session.request.return_value.__aenter__.return_value
        response.raise_for_status = MagicMock()
        response.content_type = "application/json"
        response.json = AsyncMock(return_value={"result": {"ok": True}})
        request = PrepReq("https://example.invalid", session, "UTC")
        request.base_headers = {"Accept": "application/json"}
        headers = {"F-Session": "test-f-session", "X-Session": "test-x-session"}
        with self.assertLogs("custom_components.petkit_feeder", "DEBUG") as logs:
            result = await request.request("GET", "records?signature=test-signature", headers=headers)
        self.assertEqual(result, {"ok": True})
        self.assertEqual(session.request.call_args.kwargs["headers"], headers | request.base_headers)
        self.assertEqual([r.getMessage() for r in logs.records], ["Request: GET https://example.invalid/records"])

    async def test_camera_records_do_not_log_keys(self):
        key = "test-camera-key"
        client = PetKitClient("test", "test", "CN", "UTC", session=MagicMock())
        client.get_session_id = AsyncMock(return_value={})
        device = SimpleNamespace(device_type="d4h", device_id=21)
        feeder = Feeder.model_construct(id=21, name="Feeder")
        client.petkit_entities[21] = feeder
        records = {"feed": [{"items": [{"aesKey": key, "aesKey1": key + "-1"}]}]}
        client.req.request = AsyncMock(return_value=records)
        with self.assertLogs("custom_components.petkit_feeder", "DEBUG") as logs:
            await client._fetch_device_data(device, FeederRecord)
            self.assertEqual(feeder.device_records.feed[0].items[0].aes_key, key)
            await client._fetch_weekly_feeding_records(device)
            self.assertEqual(len(feeder.device_records.feed), 7)
        self.assertNotIn(key, "\n".join(logs.output))
