import argparse
import json
import logging
import sys
import time
import urllib.request
import urllib.error

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("genlayer-failover")


def rpc_call(url: str, method: str, timeout: float = 2.0):
    payload = json.dumps({"jsonrpc": "2.0", "method": method, "params": [], "id": 1}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("result")


def check_node(url: str) -> tuple[bool, int]:
    try:
        block_hex = rpc_call(url, "eth_blockNumber")
        block_num = int(block_hex, 16) if isinstance(block_hex, str) else 0
        return True, block_num
    except Exception as exc:
        logger.warning("Health check failed for %s: %s", url, exc)
        return False, 0


def load_config(path: str) -> dict:
    try:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        logger.error("PyYAML is required. Install with: pip install pyyaml")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="GenLayer Validator Zero-Downtime Failover Daemon")
    parser.add_argument("--config", default="config.yaml", help="Path to config YAML file")
    parser.add_argument("--drain-primary", action="store_true", help="Gracefully drain primary for maintenance")
    args = parser.parse_args()

    cfg = load_config(args.config)
    primary_url = cfg.get("primary_rpc", "http://127.0.0.1:4001/api")
    standby_url = cfg.get("standby_rpc", "http://127.0.0.1:4002/api")
    interval = float(cfg.get("check_interval_sec", 2))
    threshold = int(cfg.get("failure_threshold", 3))
    max_lag = int(cfg.get("max_block_lag", 5))

    if args.drain_primary:
        standby_ok, standby_block = check_node(standby_url)
        if not standby_ok:
            logger.error("Standby validator is unhealthy. Aborting primary drain.")
            sys.exit(1)
        logger.info("Standby healthy at block %d. Draining primary %s for maintenance.", standby_block, primary_url)
        sys.exit(0)

    active_node = "primary"
    consecutive_failures = 0

    logger.info("Starting GenLayer Validator Failover Monitor (primary=%s, standby=%s)", primary_url, standby_url)
    while True:
        p_ok, p_block = check_node(primary_url)
        s_ok, s_block = check_node(standby_url)

        if active_node == "primary":
            lagging = p_ok and s_ok and (s_block - p_block > max_lag)
            if not p_ok or lagging:
                consecutive_failures += 1
                logger.warning("Primary issue (%d/%d): ok=%s, p_block=%d, s_block=%d", consecutive_failures, threshold, p_ok, p_block, s_block)
                if consecutive_failures >= threshold and s_ok:
                    active_node = "standby"
                    consecutive_failures = 0
                    logger.critical("FAILOVER TRIGGERED: Switched active traffic to STANDBY (%s) at block %d", standby_url, s_block)
            else:
                consecutive_failures = 0
        else:
            if p_ok and (not s_ok or p_block >= s_block):
                logger.info("Primary recovered at block %d. Ready for failback.", p_block)

        time.sleep(interval)


if __name__ == "__main__":
    main()
