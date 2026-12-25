"""Start the local Brainstorm editor in this directory."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
INSTANCE = hashlib.sha256(str(ROOT).casefold().encode('utf-8')).hexdigest()[:20]
LOCAL = ROOT / '.local'
STATE = LOCAL / 'server.json'
SERVER = ROOT / 'brainstorm/server.py'
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def windows(script, **values):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([str(shell), '-NoProfile', '-NonInteractive', '-STA', '-Command',
                    "$ErrorActionPreference='Stop'\n" + script],
                   env={**os.environ, **values}, creationflags=subprocess.CREATE_NO_WINDOW, check=True)


def stop_previous():
    # Old releases could bind the same port and overwrite server.json. Match
    # the exact script path for this copy, never a port or a saved PID alone.
    windows(r"""
$scriptPath = [regex]::Escape($env:BRAINSTORM_SERVER)
$pattern = '^(?:"[^"]+"|\S+)\s+(?:-B\s+)?"?' + $scriptPath + '"?(?:\s+--port\s+\d+)?\s*$'
$servers = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -match $pattern }
foreach ($server in $servers) {
    $process = Get-Process -Id $server.ProcessId -ErrorAction SilentlyContinue
    if (!$process -or $process.HasExited) { continue }
    if ([Math]::Abs(($process.StartTime - $server.CreationDate).TotalSeconds) -ge 1) {
        throw 'Process identity changed during Brainstorm restart'
    }
    Stop-Process -InputObject $process -Force
    if (!$process.WaitForExit(5000)) { throw 'Previous Brainstorm service did not stop' }
}
""", BRAINSTORM_SERVER=str(SERVER))


def ready(pid=None):
    try:
        state = json.loads(STATE.read_text(encoding='utf-8'))
        port = state['port']
        if type(port) is not int or not 1 <= port <= 65535 or state['instance'] != INSTANCE:
            return None
        if pid is not None and state['pid'] != pid:
            return None
        with HTTP.open(f'http://127.0.0.1:{port}/api/health', timeout=1) as response:
            health = json.load(response)
        if (health['application'] == 'modern-data-brainstorm' and health['instance'] == INSTANCE
                and health['pid'] == state['pid']):
            return state
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        pass
    return None


def launch(args):
    for relative in ['data/brainstorm_0552.json', 'references/retail.json', 'brainstorm/server.py',
                     'brainstorm/web/app.js', 'brainstorm/web/ratings.js', 'brainstorm/web/index.html']:
        if not (ROOT/relative).is_file():
            raise SystemExit('缺少文件 ' + relative + '。请完整解压 modern data 文件夹。')
    if os.name == 'nt' and (args.restart or not args.no_browser):
        stop_previous()
    else:
        state = ready()
        if state:
            return state
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    with (LOCAL/'brainstorm-server.log').open('ab') as log:
        process = subprocess.Popen([sys.executable, '-B', str(SERVER), '--port', str(args.port)],
                                   cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=log, creationflags=flags)
    deadline = time.monotonic()+15
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit('服务启动失败，请查看 .local/brainstorm-server.log')
        state = ready(process.pid)
        if state:
            return state
        time.sleep(.15)
    process.terminate()
    process.wait(timeout=5)
    raise SystemExit('服务启动超时，请查看 .local/brainstorm-server.log')


def show_address(url, pid):
    windows(r"""
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Brainstorm · 本地编辑器'
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 10)
$form.ClientSize = New-Object System.Drawing.Size(454,156)
$label = New-Object System.Windows.Forms.Label
$label.SetBounds(18,16,418,26)
$label.Text = '服务已启动。请复制下面的地址，在浏览器中打开。'
$address = New-Object System.Windows.Forms.TextBox
$address.SetBounds(20,50,414,30)
$address.Text = $env:BRAINSTORM_URL
$address.ReadOnly = $true
$copy = New-Object System.Windows.Forms.Button
$copy.SetBounds(220,101,112,34)
$copy.Text = '复制地址'
$copy.Add_Click({
    try {
        [System.Windows.Forms.Clipboard]::SetText($address.Text)
        $copy.Text = '已复制'
    } catch { $address.Focus(); $address.SelectAll(); $copy.Text = '请按 Ctrl+C' }
})
$close = New-Object System.Windows.Forms.Button
$close.SetBounds(342,101,92,34)
$close.Text = '关闭'
$close.DialogResult = 'Cancel'
$form.Controls.AddRange(@($label,$address,$copy,$close))
$form.AcceptButton = $copy
$form.CancelButton = $close
$form.Add_Shown({ $form.Activate(); $address.Focus(); $address.SelectAll() })
$service = Get-Process -Id ([int]$env:BRAINSTORM_PID) -ErrorAction SilentlyContinue
if (!$service) { exit 0 }
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 500
$timer.Add_Tick({ if ($service.HasExited) { $form.Close() } })
$timer.Start()
[void]$form.ShowDialog()
$timer.Dispose()
$form.Dispose()
""", BRAINSTORM_URL=url, BRAINSTORM_PID=str(pid))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18731)
    parser.add_argument('--no-browser', action='store_true', help='Print the URL without a dialog')
    parser.add_argument('--restart', action='store_true', help='Restart even in silent mode on Windows')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Invalid port')
    LOCAL.mkdir(exist_ok=True)
    with (LOCAL/'launch.lock').open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            # Windows permits locking a byte beyond EOF. Initializing an
            # empty file before acquiring the lock races another launcher.
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        try:
            state = launch(args)
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    url = f"http://127.0.0.1:{state['port']}"
    print(url, flush=True)
    if os.name == 'nt' and not args.no_browser:
        show_address(url, state['pid'])


if __name__ == '__main__':
    main()
