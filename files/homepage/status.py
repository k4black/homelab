#!/usr/bin/env python3
"""Publish Docker state and local HTTP results for a Homepage dashboard."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

WYSE5070_LABELS = {
    "glances": ("Glances", "http://127.0.0.1:61208/api/4/status"),
    "home-assistant": ("Home Assistant", "http://127.0.0.1:8123/"),
    "homepage": ("Homepage", "http://127.0.0.1:3000/"),
    "matter-server": ("Matter Server", None),
    "netdata": ("Netdata", "http://127.0.0.1:19999/api/v1/info"),
    "otbr": ("OpenThread Border Router", None),
    "pihole": ("Pi-hole", "http://127.0.0.1:8053/admin/"),
    "tailscale": ("Tailscale", None),
}

PROBE = """
let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => { input += chunk; });
process.stdin.on('end', async () => {
  const options = { redirect: 'manual' };
  const entries = await Promise.all(Object.entries(JSON.parse(input)).map(async ([name, url]) => {
    try {
      const allowedHost = process.env.HOMEPAGE_ALLOWED_HOSTS?.split(",")[0];
      const headers = name === "Homepage" && allowedHost && allowedHost !== "*"
        ? { Host: allowedHost }
        : {};
      const response = await fetch(url, { ...options, headers, signal: AbortSignal.timeout(2500) });
      if (response.body) await response.body.cancel();
      return [name, response.status];
    } catch {
      return [name, null];
    }
  }));
  console.log(JSON.stringify(Object.fromEntries(entries)));
});
"""


def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, timeout=15, **kwargs)


def probe_host(url):
    try:
        with urlopen(url, timeout=3) as response:
            return response.status
    except HTTPError as error:
        return error.code
    except (TimeoutError, URLError):
        return None


def main():
    host, project_path = sys.argv[1:]
    directory = Path(project_path)
    containers = run("docker", "compose", "ps", "-a", "-q", cwd=directory).split()
    if not containers:
        raise SystemExit("No Compose containers found.")

    fields = (
        "{{.Id}}\t{{json .Config.Labels}}\t{{.State.Status}}\t"
        '{{with index .State "Health"}}{{.Status}}{{end}}'
    )
    services = {}
    urls = {}
    homepage = None
    for line in run("docker", "inspect", "--format", fields, *containers).splitlines():
        container, raw_labels, state, health = line.split("\t")
        labels = json.loads(raw_labels)
        service = labels["com.docker.compose.service"]
        if service == "homepage" and state == "running":
            homepage = container

        default_name, default_url = WYSE5070_LABELS.get(service, (service, None))
        if host != "wyse5070":
            default_name, default_url = service, None
        if service == "homepage":
            default_name, default_url = WYSE5070_LABELS["homepage"]
        name = labels.get("homepage.name", default_name)
        url = labels.get("homepage.siteMonitor") or labels.get("homepage.ping") or default_url
        if service == "pihole" and url and not urlsplit(url).path:
            url += "/admin/"
        services[name] = f"{state} ({health})" if health else state
        if url and urlsplit(url).scheme in {"http", "https"}:
            urls[name] = url

    codes = {}
    container_urls = {}
    for name, url in urls.items():
        if urlsplit(url).hostname == "host.docker.internal":
            codes[name] = probe_host(url.replace("//host.docker.internal", "//127.0.0.1", 1))
        else:
            container_urls[name] = url
    if homepage and container_urls:
        codes.update(json.loads(run("docker", "exec", "-i", homepage, "node", "-e", PROBE,
                                    input=json.dumps(container_urls))))
    rows = []
    for name in sorted(services, key=str.casefold):
        code = codes.get(name)
        http = str(code) if code else "Unreachable"
        rows.append({"name": name, "docker": services[name], "http": http if name in urls else None})

    dest = directory / "homepage-status/status.json"
    with tempfile.NamedTemporaryFile(mode="w", dir=dest.parent, delete=False) as out:
        os.chmod(out.name, 0o644)
        json.dump({"updated_at": datetime.now(timezone.utc).isoformat(), "services": rows}, out, ensure_ascii=False)
        temporary = out.name
    os.replace(temporary, dest)


if __name__ == "__main__":
    main()
