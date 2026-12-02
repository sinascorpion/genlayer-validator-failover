# GenLayer Validator Failover

A zero-downtime, active-passive failover and health-monitoring solution for **GenLayer Validators**. Designed to prevent missed consensus rounds, validator penalties, and transaction loss during node maintenance, upgrades, or unexpected hardware/network failures.

## Architecture

1. **Continuous Health Probing (`failover_daemon.py`)**:
   - Polls the primary and standby GenLayer validator RPC endpoints (`/health` / `net_version` / `eth_blockNumber`) at configurable sub-second or second intervals.
   - Tracks consecutive failures, response latency, and block-height lag against the standby node.
2. **Zero-Downtime Traffic Switching (`haproxy.cfg`)**:
   - Routes all incoming validator/RPC traffic through HAProxy using an `active/backup` backend pool.
   - Automatically drains and shifts connections to the hot-standby validator when the primary fails health checks or enters maintenance mode.
3. **Graceful Maintenance Mode**:
   - Supports manual drain/switchover via CLI (`--drain-primary`) so operators can upgrade or restart the primary validator without dropping in-flight consensus votes or transactions.

## Project Structure

- `failover_daemon.py`: Python health-check and automated failover controller with webhook/alerting support.
- `haproxy.cfg`: Production HAProxy configuration for active-passive GenLayer validator routing.
- `docker-compose.yml`: Containerized deployment for the failover controller and HAProxy load balancer.
- `config.example.yaml`: Sample configuration for primary/standby endpoints, thresholds, and alert webhooks.

## Quick Start

### 1. Configure Endpoints
Copy `config.example.yaml` to `config.yaml` and set your primary and standby validator RPC URLs:
```bash
cp config.example.yaml config.yaml
```

### 2. Run with Docker Compose
```bash
docker compose up -d
```

### 3. Manual Maintenance Switchover
To gracefully drain the primary validator before maintenance without losing transactions:
```bash
python failover_daemon.py --config config.yaml --drain-primary
```

## License
MIT
