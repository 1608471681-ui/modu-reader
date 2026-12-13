"""触发 GitHub Actions workflow 并轮询状态。"""
import json
import os
import sys
import time

import httpx

TOKEN = os.environ.get("GH_TOKEN", "")
OWNER = "1608471681-ui"
REPO = "modu-reader"
WORKFLOW = "build-ios-ipa.yml"

if not TOKEN:
    print("缺少 GH_TOKEN", file=sys.stderr)
    sys.exit(1)

H = {
    "Authorization": f"token {TOKEN}",
    "Accept": "application/vnd.github+json",
    "User-Agent": "modu-build",
}
API = f"https://api.github.com/repos/{OWNER}/{REPO}"

c = httpx.Client(headers=H, timeout=40, base_url=API)


def j(r):
    try:
        return r.json()
    except Exception:
        return {}


print("=== 1. 仓库 ===")
r = c.get("")
d = j(r)
print(f"  {d.get('full_name')}  private={d.get('private')}")

print("=== 2. workflow 是否被识别 ===")
r = c.get("/actions/workflows")
wfs = j(r).get("workflows", [])
for w in wfs:
    print(f"  {w['name']}  path={w['path']}  state={w['state']}")

has = any(WORKFLOW in w["path"] for w in wfs)
if not has:
    print("  !! 没找到 workflow，GitHub 可能还没索引，等几秒再试")

print("=== 3. 触发 ===")
r = c.post(f"/actions/workflows/{WORKFLOW}/dispatches",
           content=json.dumps({"ref": "main"}))
print(f"  status={r.status_code}")
if r.status_code not in (201, 204):
    print("  ", r.text[:400])
    sys.exit(1)

print("=== 4. 等运行出现 ===")
run_id = None
for i in range(20):
    time.sleep(3)
    r = c.get("/actions/runs", params={"per_page": 5})
    runs = j(r).get("workflow_runs", [])
    if runs:
        top = runs[0]
        run_id = top["id"]
        print(f"  找到 run #{top['run_number']}  id={run_id}  status={top['status']}")
        break
    print(f"  ...等待 {i + 1}")

if not run_id:
    print("没等到 run")
    sys.exit(1)

print("=== 5. 轮询 ===")
last = None
for i in range(180):          # 最多 15 分钟
    time.sleep(10)
    r = c.get(f"/actions/runs/{run_id}")
    run = j(r)
    st = run.get("status")
    concl = run.get("conclusion")
    if st != last:
        print(f"  [{time.strftime('%H:%M:%S')}] status={st} conclusion={concl}")
        last = st
    if st == "completed":
        print(f"\n  结果: {concl}")
        print(f"  链接: {run.get('html_url')}")
        break
else:
    print("  超时未完成")
    sys.exit(1)

if concl != "success":
    print("\n=== 失败的 job 详情 ===")
    r = c.get(f"/actions/runs/{run_id}/jobs")
    for job in j(r).get("jobs", []):
        print(f"  job: {job['name']} -> {job['conclusion']}")
        for s in job.get("steps", []):
            mark = "OK " if s.get("conclusion") == "success" else "!! "
            print(f"    {mark}{s['name']}  ({s.get('conclusion')})")
    sys.exit(2)

print("\n=== 6. 产物 ===")
r = c.get(f"/actions/runs/{run_id}/artifacts")
for a in j(r).get("artifacts", []):
    print(f"  {a['name']}  {a['size_in_bytes'] / 1024 / 1024:.1f} MB")
    print(f"  下载: {a['archive_download_url']}")
