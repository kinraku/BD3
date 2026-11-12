import os
import time
import json
import socket
import logging
import threading
from flask import Flask, jsonify, render_template
from etcd_client import EtcdClient

app = Flask(__name__, template_folder=".")

NODE_ID = os.getenv("NODE_ID", socket.gethostname())
PORT = int(os.getenv("PORT", 8000))
ETCD_ENDPOINTS = os.getenv("ETCD_ENDPOINTS", "http://etcd-1:2379,http://etcd-2:2379,http://etcd-3:2379")
HEARTBEAT_TTL = int(os.getenv("HEARTBEAT_TTL", 4))
HEARTBEAT_INTERVAL = float(os.getenv("HEARTBEAT_INTERVAL", 1.5))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - [%(levelname)s] - %(message)s")

etcd = EtcdClient(ETCD_ENDPOINTS)
current_lease_id = None

def register_all_node():
    """
    Инициализирующая процедура при старте приложения:
    Регистрирует узел в персистентном списке всех узлов кластера (без lease).
    """
    for attempt in range(15):
        try:
            node_data = {
                "node_id": NODE_ID,
                "hostname": socket.gethostname(),
                "registered_at": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            key = f"/nodes/all/{NODE_ID}"
            etcd.put(key, json.dumps(node_data))
            logging.info(f"Node {NODE_ID} successfully registered in all nodes list: {key}")
            return
        except Exception as e:
            logging.warning(f"Waiting for etcd to be ready (attempt {attempt + 1}/15)... ({e})")
            time.sleep(2)
    logging.error("Failed to register node in etcd after 15 attempts.")

def heartbeat_worker():
    """
    Фоновый поток для поддержания статуса активности узла через etcd lease.
    При падении контейнера/процесса поток завершается, keep_alive прекращается,
    и etcd автоматически удаляет узел из списка активных по истечении TTL.
    (Graceful shutdown намеренно НЕ используется).
    """
    global current_lease_id
    while True:
        try:
            if current_lease_id is None:
                current_lease_id = etcd.grant_lease(HEARTBEAT_TTL)
                key = f"/nodes/active/{NODE_ID}"
                data = {
                    "node_id": NODE_ID,
                    "active_since": time.strftime("%Y-%m-%d %H:%M:%S")
                }
                etcd.put(key, json.dumps(data), lease_id=current_lease_id)
                logging.info(f"Active lease granted (ID: {current_lease_id}) for node {NODE_ID}")
            else:
                etcd.keep_alive(current_lease_id)
        except Exception as e:
            logging.error(f"Heartbeat error on node {NODE_ID}: {e}")
            current_lease_id = None
        time.sleep(HEARTBEAT_INTERVAL)

# Эндпоинт 1: список всех узлов кластера приложения
@app.route("/nodes")
@app.route("/nodes/all")
def get_all_nodes():
    try:
        raw_nodes = etcd.get_prefix("/nodes/all/")
        nodes = []
        for val in raw_nodes.values():
            try:
                nodes.append(json.loads(val))
            except Exception:
                nodes.append({"raw": val})
        return jsonify({
            "current_node": NODE_ID,
            "total_count": len(nodes),
            "nodes": sorted(nodes, key=lambda x: x.get("node_id", ""))
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Эндпоинт 2: список активных узлов кластера приложения
@app.route("/nodes/active")
def get_active_nodes():
    try:
        raw_active = etcd.get_prefix("/nodes/active/")
        active_nodes = []
        for val in raw_active.values():
            try:
                active_nodes.append(json.loads(val))
            except Exception:
                active_nodes.append({"raw": val})
        return jsonify({
            "current_node": NODE_ID,
            "active_count": len(active_nodes),
            "active_nodes": sorted(active_nodes, key=lambda x: x.get("node_id", ""))
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/health")
def health():
    return jsonify({"status": "ok", "node_id": NODE_ID})

@app.route("/")
def index():
    try:
        all_data = get_all_nodes().get_json()
        active_data = get_active_nodes().get_json()
        all_nodes = all_data.get("nodes", []) if all_data else []
        active_nodes = active_data.get("active_nodes", []) if active_data else []
        active_ids = {n.get("node_id") for n in active_nodes}

        return render_template(
            "index.html",
            current_node=NODE_ID,
            all_nodes=all_nodes,
            active_nodes=active_nodes,
            active_ids=active_ids
        )
    except Exception as e:
        return f"<h1>Ошибка получения состояния кластера: {e}</h1>", 500

def start_background_tasks():
    # Отдельный поток инициализации и heartbeat
    register_all_node()
    hb_thread = threading.Thread(target=heartbeat_worker, daemon=True)
    hb_thread.start()

if __name__ == "__main__":
    t = threading.Thread(target=start_background_tasks, daemon=True)
    t.start()
    app.run(host="0.0.0.0", port=PORT)
