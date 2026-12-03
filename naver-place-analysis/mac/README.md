# HITEL Naver Place — iMac only
Port 9555, dedicated runner label hitel-naverplace-mac. Do not alter ports 9666/9777 or the existing runner.
Reference watchdog: lyonbegin/hitel-scribd-runner@f42d8fd751027c1bb7b900b86d040644c0c8535b, only directory/log names changed.
The public development repository must not have an attached iMac runner. Private execution repository: lyonbegin/hitel-naverplace-mac (create and register in GitHub settings manually).
## Install files in iMac Terminal
```bash
mkdir -p "$HOME/HITEL-NaverPlace-mac" "$HOME/actions-runner-naverplace"
cd "$HOME/HITEL-NaverPlace-mac"
python3 -m venv .venv
curl -fL 'https://raw.githubusercontent.com/lyonbegin/korea-prebook-miniapps/cfed9a2efe502c860605c1089310bdfd5499bb3e/naver-place-analysis/mac/probe_9555.py' -o probe_9555.py
curl -fL 'https://raw.githubusercontent.com/lyonbegin/korea-prebook-miniapps/cfed9a2efe502c860605c1089310bdfd5499bb3e/naver-place-analysis/mac/runner_watchdog.py' -o "$HOME/actions-runner-naverplace/runner_watchdog.py"
curl -fL 'https://raw.githubusercontent.com/lyonbegin/korea-prebook-miniapps/cfed9a2efe502c860605c1089310bdfd5499bb3e/naver-place-analysis/mac/private-workflow.yml' -o private-workflow.yml
.venv/bin/python -m py_compile probe_9555.py "$HOME/actions-runner-naverplace/runner_watchdog.py"
.venv/bin/python "$HOME/actions-runner-naverplace/runner_watchdog.py" --self-test
```
Create a private repository with main branch; upload private-workflow.yml to .github/workflows/ready.yml there (not here). Restrict repository collaborators and protect main. Register a dedicated macOS runner in the private repository Settings > Actions > Runners, using its official generated commands in ~/actions-runner-naverplace. Select architecture from uname -m. Set additional label hitel-naverplace-mac. Never share registration token in chat or commit it. Do not run a second listener or install a competing service.
If port 9555 is free, launch Chrome with a separate profile:
```bash
lsof -nP -iTCP:9555 -sTCP:LISTEN
```
Only if no listener exists:
```bash
open -na "Google Chrome" --args --remote-debugging-port=9555 --remote-debugging-address=127.0.0.1 --user-data-dir="$HOME/HITEL-NaverPlace-mac/chrome-profile" "https://map.naver.com/p/"
```
Keep one tab; no login required. Existing listener must be inspected, not killed.
```bash
"$HOME/HITEL-NaverPlace-mac/.venv/bin/python" "$HOME/HITEL-NaverPlace-mac/probe_9555.py"
```
After runner registration and stopping only its own prior listener, start in a separate Terminal:
```bash
caffeinate -i "$HOME/HITEL-NaverPlace-mac/.venv/bin/python" "$HOME/actions-runner-naverplace/runner_watchdog.py"
```
Keep this terminal alive. No display wake assertion is requested. Do not change the existing power settings. Manual workflow_dispatch readiness then daily schedule 00:00 UTC (09:00 KST). This workflow only checks local Chrome CDP readiness, not collection. Real query validation, authorized acquisition, data import and resume jobs remain separate pending work.
