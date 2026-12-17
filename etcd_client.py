import base64
import json
import logging
import requests

class EtcdClient:
    """
    Отказоустойчивый клиент для работы с etcd v3 через встроенный gRPC-JSON HTTP Gateway.
    Поддерживает перебор списка эндпоинтов кластера при сбоях узлов.
    """
    def __init__(self, endpoints):
        if isinstance(endpoints, str):
            self.endpoints = [e.strip() for e in endpoints.split(",") if e.strip()]
        else:
            self.endpoints = list(endpoints)
        self.session = requests.Session()

    def _request(self, path, payload):
        """Выполняет запрос с автоматическим failover между узлами etcd."""
        last_exception = None
        for endpoint in self.endpoints:
            url = f"{endpoint.rstrip('/')}{path}"
            try:
                resp = self.session.post(url, json=payload, timeout=2.0)
                if resp.status_code == 200:
                    return resp.json()
                logging.warning(f"etcd response {resp.status_code} from {url}: {resp.text}")
            except Exception as e:
                last_exception = e
                logging.debug(f"Failed to request {url}: {e}")
                continue
        if last_exception:
            raise RuntimeError(f"Все узлы etcd недоступны ({self.endpoints}): {last_exception}")
        raise RuntimeError(f"Все узлы etcd недоступны ({self.endpoints})")

    @staticmethod
    def _b64e(val):
        if isinstance(val, str):
            val = val.encode("utf-8")
        return base64.b64encode(val).decode("utf-8")

    @staticmethod
    def _b64d(val):
        return base64.b64decode(val).decode("utf-8")

    @staticmethod
    def _get_prefix_end(prefix):
        """Вычисляет верхнюю границу диапазона ключей для префиксного поиска в etcd."""
        prefix_bytes = bytearray(prefix.encode("utf-8"))
        for i in reversed(range(len(prefix_bytes))):
            if prefix_bytes[i] < 0xFF:
                prefix_bytes[i] += 1
                return bytes(prefix_bytes[:i+1])
        return b"\x00"

    def put(self, key, value, lease_id=None):
        """Запись ключа в etcd (опционально с привязкой к lease)."""
        payload = {
            "key": self._b64e(key),
            "value": self._b64e(value)
        }
        if lease_id is not None:
            payload["lease"] = int(lease_id)
        return self._request("/v3/kv/put", payload)

    def get_prefix(self, prefix):
        """Чтение всех ключей с заданным префиксом."""
        range_end = self._get_prefix_end(prefix)
        payload = {
            "key": self._b64e(prefix),
            "range_end": self._b64e(range_end)
        }
        data = self._request("/v3/kv/range", payload)
        result = {}
        for kv in data.get("kvs", []):
            k = self._b64d(kv["key"])
            v = self._b64d(kv["value"])
            result[k] = v
        return result

    def grant_lease(self, ttl):
        """Создание временного lease с заданным временем жизни в секундах."""
        payload = {"TTL": int(ttl), "ID": 0}
        data = self._request("/v3/lease/grant", payload)
        return int(data["ID"])

    def keep_alive(self, lease_id):
        """Продление срока действия lease (heartbeat)."""
        payload = {"ID": int(lease_id)}
        response = self._request("/v3/lease/keepalive", payload)
        if int(response.get("result", {}).get("TTL", 0)) <= 0:
            raise RuntimeError("Lease expired, registration required")
        return response
