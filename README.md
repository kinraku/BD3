# Лабораторная работа №3: Распределённые хранилища данных (etcd)

## Архитектура системы

- **Кластер etcd:** 3 узла (`etcd-1`, `etcd-2`, `etcd-3`), работающие в отказоустойчивом режиме консенсуса Raft (клиентские порты: 2371, 2372, 2373; peer-порты: 2380).
- **Экземпляры приложения:**
  - `app-1` (порт 8001:8000)
  - `app-2` (порт 8002:8000)
  - `app-3` (порт 8003:8000)
  - `app-4` (порт 8004:8000, резервный узел для тестирования масштабирования)
- **Принцип работы Service Discovery:**
  - **Список всех узлов:** при старте контейнер записывает постоянный ключ `/nodes/all/<node_id>` в etcd.
  - **Список активных узлов:** при старте контейнер запрашивает у etcd временный `Lease` с TTL = 4 сек и привязывает к нему ключ `/nodes/active/<node_id>`. Фоновый поток приложения каждые 1.5 сек отправляет `keepalive`. При аварийной остановке контейнера (`stop` / `kill`) keepalive прекращается, и etcd автоматически удаляет узел из списка активных по истечении TTL без использования graceful shutdown.

---

## Запуск системы

```bash
docker compose up -d
```

Проверить статус контейнеров:
```bash
docker compose ps
```

---

## Эндпоинты приложения

| Эндпоинт | Описание |
|----------|----------|
| `GET /` | Веб-интерфейс со статусом текущего узла, общим и активным списком узлов |
| `GET /nodes` (или `/nodes/all`) | JSON со списком всех когда-либо зарегистрированных узлов кластера |
| `GET /nodes/active` | JSON со списком только работающих (активных) узлов кластера |
| `GET /health` | Проверка жизнеспособности сервиса |

Примеры запросов через curl:
```bash
# Список всех узлов
curl http://localhost:8001/nodes

# Список активных узлов
curl http://localhost:8001/nodes/active
```

---

## Автоматическая проверка сценариев (по методичке)

Для проверки всех 7 контрольных сценариев из методички запустите скрипт:

```bash
./test_scenarios.sh
```

### Сценарии тестирования вручную:

1. **Инициализация системы:**
   ```bash
   curl http://localhost:8001/nodes/active
   # Должны отображаться app-1, app-2, app-3
   ```

2. **Отказ одного узла (app-2):**
   ```bash
   docker compose stop app-2
   sleep 5
   curl http://localhost:8001/nodes        # Содержит app-1, app-2, app-3
   curl http://localhost:8001/nodes/active # Содержит только app-1 и app-3
   ```

3. **Отказ всех узлов, кроме одного (app-3):**
   ```bash
   docker compose stop app-3
   sleep 5
   curl http://localhost:8001/nodes/active # Содержит только app-1
   ```

4. **Восстановление всех узлов:**
   ```bash
   docker compose start app-2 app-3
   sleep 7
   curl http://localhost:8001/nodes/active # Снова отображает app-1, app-2, app-3
   ```

5. **Добавление нового узла в кластер (app-4):**
   ```bash
   docker compose --profile manual up -d app-4
   sleep 7
   curl http://localhost:8004/nodes        # Проверка с нового узла app-4
   curl http://localhost:8001/nodes        # Проверка с существующего узла app-1
   ```

6. **Отказ свежедобавленного узла:**
   ```bash
   docker compose stop app-4
   sleep 5
   curl http://localhost:8001/nodes/active # app-4 исключён из активных
   ```

7. **Отказ узла etcd (etcd-1):**
   ```bash
   docker compose stop etcd-1
   curl http://localhost:8001/nodes/active # Система продолжает отвечать штатно
   docker compose start etcd-1
   ```
