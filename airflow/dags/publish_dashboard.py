"""
Publish the dashboard JSON to GitHub, so Vercel redeploys the live website.

Runs whenever export_dashboard updates the DASHBOARD_JSON asset.
Uses the GitHub API with a fine-grained token (this repo only, Contents read/write),
stored in .env as GITHUB_TOKEN. Makes ONE commit with only the files that changed,
and no commit at all if the dengue data did not change (a new export timestamp
in meta.json alone is not a reason to publish).
"""
import base64
import hashlib
import json
import os
from pathlib import Path

import pendulum
import requests
from airflow.sdk import dag, task

from denguewatch_lib.assets import DASHBOARD_JSON

TZ = "Asia/Colombo"
EXPORT_DIR = Path("/opt/airflow/dashboard_data")
# where the website reads its data in the repo
REPO_DATA_PATH = "frontend/public/data"
FILES = ["latest.json", "history.json", "yearly.json", "meta.json"]
BRANCH = "main"
API = "https://api.github.com"


def git_blob_sha(data: bytes) -> str:
    """The same fingerprint git uses for a file, so we can tell if it changed."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def check_exports() -> dict[str, bytes]:
    """Quality gate: never publish missing, broken or incomplete data."""
    contents = {}
    for name in FILES:
        path = EXPORT_DIR / name
        if not path.exists():
            raise FileNotFoundError(f"{name} is missing in {EXPORT_DIR}")
        data = path.read_bytes()
        json.loads(data)  # raises if the file is not valid JSON
        contents[name] = data
    districts = len(json.loads(contents["latest.json"]))
    if districts != 25:
        raise ValueError(
            f"latest.json has {districts} districts, expected 25. Not publishing.")
    return contents


@dag(
    dag_id="publish_dashboard",
    schedule=[DASHBOARD_JSON],
    start_date=pendulum.datetime(2026, 12, 1, tz=TZ),
    catchup=False,
    max_active_runs=1,
    tags=["denguewatch", "publish", "dashboard"],
    doc_md=__doc__,
)
def publish_dashboard():

    @task(retries=3, retry_delay=pendulum.duration(minutes=10))
    def publish() -> str:
        token = os.environ.get("GITHUB_TOKEN", "")
        repo = os.environ.get("GITHUB_REPO", "")
        if not token or not repo:
            raise ValueError(
                "GITHUB_TOKEN and GITHUB_REPO must be set in .env")

        contents = check_exports()

        session = requests.Session()
        session.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "DengueWatchLK-publisher",
        })
        base = f"{API}/repos/{repo}"

        def call(method: str, url: str, **kwargs) -> dict:
            resp = session.request(method, url, timeout=60, **kwargs)
            if resp.status_code >= 400:
                # Show GitHub's message, never the request headers (they contain the token)
                message = resp.json().get("message", "") if resp.content else ""
                raise RuntimeError(
                    f"GitHub API {method} {url} -> HTTP {resp.status_code}: {message}")
            return resp.json()

        # Current state of the branch on GitHub
        head_sha = call(
            "GET", f"{base}/git/ref/heads/{BRANCH}")["object"]["sha"]
        base_tree = call(
            "GET", f"{base}/git/commits/{head_sha}")["tree"]["sha"]
        tree = call("GET", f"{base}/git/trees/{base_tree}",
                    params={"recursive": "1"})
        remote = {item["path"]: item["sha"]
                  for item in tree["tree"] if item["type"] == "blob"}

        # Upload only the files that changed
        changes = []
        for name, data in contents.items():
            path = f"{REPO_DATA_PATH}/{name}"
            if remote.get(path) == git_blob_sha(data):
                continue
            blob = call("POST", f"{base}/git/blobs", json={
                "content": base64.b64encode(data).decode("ascii"),
                "encoding": "base64",
            })
            changes.append({"path": path, "mode": "100644",
                           "type": "blob", "sha": blob["sha"]})

        # meta.json always differs (it holds the export time), so only publish
        # when real dengue data changed: latest, history or yearly
        data_changed = [
            c for c in changes if not c["path"].endswith("/meta.json")]
        if not data_changed:
            print("No changes: the dengue data on GitHub is already up to date "
                  "(only the export timestamp differs).")
            return "no changes"

        # One commit with all changed files (data + meta), then move the branch to it
        week = json.loads(contents["meta.json"]).get(
            "latest_week_start", "unknown week")
        new_tree = call("POST", f"{base}/git/trees",
                        json={"base_tree": base_tree, "tree": changes})
        commit = call("POST", f"{base}/git/commits", json={
            "message": f"Update dashboard data (week of {week}) [automated]",
            "tree": new_tree["sha"],
            "parents": [head_sha],
        })
        call("PATCH", f"{base}/git/refs/heads/{BRANCH}",
             json={"sha": commit["sha"], "force": False})

        files = ", ".join(c["path"].rsplit("/", 1)[-1] for c in changes)
        print(
            f"Committed {commit['sha'][:7]} with {len(changes)} file(s): {files}. Vercel will redeploy.")
        return commit["sha"]

    publish()


publish_dashboard()
