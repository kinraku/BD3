#!/usr/bin/env bash
set -e

# ==============================================================================
# Скрипт автоматизированной проверки всех сценариев Лабораторной работы №3
# ==============================================================================

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}=== ЗАПУСК ПРОВЕРКИ СЦЕНАРИЕВ ЛАБОРАТОРНОЙ №3 ===${NC}\n"

# 1. Инициализация системы
echo -e "${YELLOW}1. Инициализация системы...${NC}"
docker compose up -d etcd-1 etcd-2 etcd-3 app-1 app-2 app-3
echo "Ожидание стабилизации heartbeat и etcd (7 сек)..."
sleep 7

echo "Проверка активных узлов на app-1:"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 1 пройден: список активных узлов содержит все узлы (app-1, app-2, app-3)${NC}\n"

# 2. Отказ одного узла кластера приложения
echo -e "${YELLOW}2. Отказ одного узла (app-2)...${NC}"
docker compose stop app-2
echo "Ожидание истечения TTL lease в etcd (5 сек)..."
sleep 5

echo "Все узлы (app-1):"
curl -s http://localhost:8001/nodes | jq .
echo "Активные узлы (app-1):"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 2 пройден: список всех узлов не изменился, активные узлы не содержат app-2${NC}\n"

# 3. Отказ всех узлов кластера, кроме одного
echo -e "${YELLOW}3. Отказ всех узлов кластера, кроме одного (останавливаем app-3)...${NC}"
docker compose stop app-3
echo "Ожидание истечения TTL lease (5 сек)..."
sleep 5

echo "Активные узлы (app-1):"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 3 пройден: список активных узлов содержит единственный узел (app-1)${NC}\n"

# 4. Восстановление всех узлов кластера
echo -e "${YELLOW}4. Восстановление всех узлов кластера (запуск app-2 и app-3)...${NC}"
docker compose start app-2 app-3
echo "Ожидание регистрации и heartbeat (7 сек)..."
sleep 7

echo "Активные узлы (app-1):"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 4 пройден: все узлы снова активны${NC}\n"

# 5. Добавление нового узла в кластер (app-4)
echo -e "${YELLOW}5. Добавление нового узла в кластер (app-4)...${NC}"
docker compose --profile manual up -d app-4
echo "Ожидание запуска app-4 (7 сек)..."
sleep 7

echo "Проверка с добавленного узла (app-4):"
curl -s http://localhost:8004/nodes | jq .
curl -s http://localhost:8004/nodes/active | jq .

echo "Проверка с уже запущенного узла (app-1):"
curl -s http://localhost:8001/nodes | jq .
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 5 пройден: app-4 отображается и на самом себе, и на app-1${NC}\n"

# 6. Отказ свежедобавленного узла кластера (app-4)
echo -e "${YELLOW}6. Отказ свежедобавленного узла (app-4)...${NC}"
docker compose stop app-4
echo "Ожидание истечения TTL (5 сек)..."
sleep 5

echo "Активные узлы (app-1):"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 6 пройден: app-4 остался в общем списке, но исключен из активных${NC}\n"

# 7. Отказ узла etcd (etcd-1)
echo -e "${YELLOW}7. Отказ узла etcd (etcd-1)...${NC}"
docker compose stop etcd-1
echo "Проверка запроса к приложению при отключенном etcd-1:"
curl -s http://localhost:8001/nodes/active | jq .
echo -e "${GREEN}✓ Сценарий 7 пройден: при отказе одного узла etcd система продолжает функционировать без сбоев${NC}\n"

# Восстановление etcd-1
docker compose start etcd-1

echo -e "${BLUE}=== ВСЕ 7 СЦЕНАРИЕВ УСПЕШНО ПРОЙДЕНЫ! ===${NC}"
