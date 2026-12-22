"""
Executes the actual migration step ("simulate container-based workload
deployment" / Proposed System). Runs a real `docker run` when the
Docker CLI is available; otherwise falls back to a clearly-labeled
simulation so the graph is still runnable on a machine without Docker
(e.g. a laptop being used just to demo the scheduling logic).

DEFAULT_IMAGE is only used when no image is supplied by the caller -
pass a real `image` (and, if it needs one, `docker_run_args`) from the
workload request instead of editing this file per workload. See
WorkloadRequest.workload_image / workload_docker_args in state.py.
"""

import shutil
import subprocess
from typing import List, Optional, Sequence

DEFAULT_IMAGE = "hello-world"


def migrate_workload(
    workload_id: str,
    target_region: str,
    image: Optional[str] = None,
    docker_run_args: Optional[Sequence[str]] = None,
) -> List[str]:
    log: List[str] = []
    image = image or DEFAULT_IMAGE

    if shutil.which("docker") is None:
        log.append("NOTE: Docker CLI not found on this host - simulating migration only.")
        log.append(f"[simulated] workload '{workload_id}' would be redeployed to region '{target_region}' using image '{image}'.")
        return log

    container_name = f"{workload_id}-{target_region}".lower().replace(" ", "-")

    try:
        # Idempotent: remove any previous instance of this workload first.
        subprocess.run(["docker", "rm", "-f", container_name], capture_output=True, text=True)

        cmd = [
            "docker", "run", "-d", "--name", container_name,
            "-e", f"REGION={target_region}",
            "-e", f"WORKLOAD_ID={workload_id}",
        ]
        # Extra flags for the real image (ports, volumes, restart policy,
        # command overrides, etc.) - e.g. ["-p", "8080:80", "--restart", "unless-stopped"]
        if docker_run_args:
            cmd.extend(docker_run_args)
        cmd.append(image)

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            log.append(f"ERROR: docker run failed for image '{image}': {result.stderr.strip()}")
        else:
            container_id = result.stdout.strip()[:12]
            log.append(
                f"Migrated '{workload_id}' -> container '{container_name}' "
                f"(image '{image}') in region '{target_region}' (container id {container_id})."
            )
    except Exception as e:  # noqa: BLE001 - want any docker failure to become a log line, not a crash
        log.append(f"ERROR: docker migration failed: {e}")

    return log
